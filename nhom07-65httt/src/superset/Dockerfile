FROM apache/superset:6.1.0

USER root
RUN pip install --no-cache-dir psycopg2-binary==2.9.9 \
RUN pip install --no-cache-dir \
        --target="$(/app/.venv/bin/python -c 'import site; print(site.getsitepackages()[0])')" \
        psycopg2-binary==2.9.9 \
    && mkdir -p /app/superset_home \
    && chown -R superset:superset /app/superset_home
COPY --chown=superset:superset superset_config.py /app/superset_config.py
COPY --chown=superset:superset superset-bootstrap.sh /app/superset-bootstrap.sh
COPY --chown=superset:superset build_bi_dashboard_bundle.py /app/build_bi_dashboard_bundle.py
RUN chmod 0555 /app/superset-bootstrap.sh

USER superset
ENV SUPERSET_CONFIG_PATH=/app/superset_config.py

CMD ["/app/superset-bootstrap.sh"]
