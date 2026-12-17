import json
from urllib.parse import urlencode, urlsplit

import requests
from django.conf import settings


class CiviCRMError(Exception):
    def __init__(self, code, *, unavailable=False):
        super().__init__(code)
        self.code = code
        self.unavailable = unavailable


def _base_url():
    base = getattr(settings, "CIVICRM_API_BASE_URL", "").strip().rstrip("/")
    try:
        parsed = urlsplit(base)
        port = parsed.port
    except ValueError:
        raise CiviCRMError("civicrm_not_configured", unavailable=True) from None
    internal_http = parsed.scheme == "http" and parsed.hostname == "civicrm" and port in (None, 80)
    # Docker Desktop can route the web container to a CRM in a separate
    # Compose project through the host's published local port.
    docker_desktop_gateway = (
        parsed.scheme == "http"
        and parsed.hostname == "host.docker.internal"
        and port == 8760
    )
    if (
        not base
        or (parsed.scheme != "https" and not (internal_http or docker_desktop_gateway))
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or "\\" in base
    ):
        raise CiviCRMError("civicrm_not_configured", unavailable=True)
    return base


def _public_base_url():
    base = getattr(settings, "CIVICRM_PUBLIC_BASE_URL", "").strip().rstrip("/")
    if not base:
        base = getattr(settings, "CIVICRM_API_BASE_URL", "").strip().rstrip("/")
    try:
        parsed = urlsplit(base)
        parsed.port
    except ValueError:
        return None
    local_http = parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
    if (
        not base
        or (parsed.scheme != "https" and not local_http)
        or not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.query
        or parsed.fragment
        or "\\" in base
    ):
        return None
    return base


def integration_enabled():
    if not getattr(settings, "CAFEFLOW_CIVICRM_ENABLED", False):
        return False
    if not getattr(settings, "CIVICRM_API_TOKEN", "").strip():
        return False
    try:
        _base_url()
    except CiviCRMError:
        return False
    return True


def contact_admin_url(contact_id):
    base = _public_base_url()
    if base is None:
        return None
    return f"{base}/civicrm/contact/view?{urlencode({'reset': 1, 'cid': int(contact_id)})}"


def _request_contacts(params):
    if not getattr(settings, "CAFEFLOW_CIVICRM_ENABLED", False):
        raise CiviCRMError("civicrm_disabled", unavailable=True)
    base = _base_url()
    token = getattr(settings, "CIVICRM_API_TOKEN", "").strip()
    if not token:
        raise CiviCRMError("civicrm_not_configured", unavailable=True)

    try:
        timeout = float(getattr(settings, "CIVICRM_TIMEOUT_SECONDS", "8"))
    except (TypeError, ValueError):
        timeout = 8
    timeout = max(1, min(timeout, 15))
    url = f"{base}/civicrm/ajax/api4/Contact/get"
    try:
        response = requests.get(
            url,
            params={"params": json.dumps(params, separators=(",", ":"))},
            headers={
                "Authorization": f"Bearer {token}",
                "X-Requested-With": "XMLHttpRequest",
                "Accept": "application/json",
            },
            timeout=(3, timeout),
            allow_redirects=False,
        )
    except requests.RequestException as error:
        raise CiviCRMError("civicrm_unreachable", unavailable=True) from None

    if response.status_code in (401, 403):
        raise CiviCRMError("civicrm_access_denied")
    if response.status_code != 200 or len(response.content) > 1_000_000:
        raise CiviCRMError("civicrm_bad_response")
    try:
        body = response.json()
    except ValueError:
        raise CiviCRMError("civicrm_bad_response") from None
    if not isinstance(body, dict) or body.get("error_code"):
        raise CiviCRMError("civicrm_bad_response")
    values = body.get("values")
    if not isinstance(values, list):
        raise CiviCRMError("civicrm_bad_response")
    return [_organization(row) for row in values]


def _organization(row):
    if not isinstance(row, dict) or row.get("contact_type") != "Organization" or row.get("is_deleted"):
        raise CiviCRMError("civicrm_invalid_contact")
    try:
        contact_id = int(row.get("id"))
    except (TypeError, ValueError, OverflowError):
        raise CiviCRMError("civicrm_invalid_contact") from None
    name = row.get("display_name")
    if contact_id < 1 or not isinstance(name, str) or not name.strip():
        raise CiviCRMError("civicrm_invalid_contact")
    return {
        "id": contact_id,
        "display_name": name.strip()[:255],
        "contact_type": "Organization",
        "is_deleted": False,
    }


def search_organizations(query, *, limit=20, offset=0):
    query = query.strip()
    return _request_contacts({
        "where": [
            ["contact_type", "=", "Organization"],
            ["is_deleted", "=", False],
            ["display_name", "LIKE", f"%{query}%"],
        ],
        "select": ["id", "display_name", "contact_type", "is_deleted"],
        "orderBy": {"display_name": "ASC"},
        "limit": limit,
        "offset": offset,
    })


def get_organization(contact_id):
    rows = _request_contacts({
        "where": [
            ["id", "=", int(contact_id)],
            ["contact_type", "=", "Organization"],
            ["is_deleted", "=", False],
        ],
        "select": ["id", "display_name", "contact_type", "is_deleted"],
        "limit": 1,
    })
    if not rows or rows[0]["id"] != int(contact_id):
        raise CiviCRMError("civicrm_contact_not_found")
    return rows[0]
