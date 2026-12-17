from decimal import Decimal, Inexact, ROUND_UP, localcontext
from unittest import TestCase

from cafeflow.price_conversion import (
    PriceConversionError,
    convert_price_to_vnd_per_kg,
    ico_cents_per_lb_to_usd_per_kg,
)


class PriceConversionTests(TestCase):
    domestic = {"currency": "VND", "unit": "vnd_per_kg", "price_type": "domestic"}
    futures = {"currency": "USD", "unit": "usd_per_tonne", "price_type": "futures_republished"}
    indicator = {"currency": "USD", "unit": "usd_cent_per_lb", "price_type": "indicator"}
    rate = Decimal("26030")

    def test_domestic_price_is_returned_exactly_without_fx(self):
        price = Decimal("115000.1250")
        self.assertEqual(convert_price_to_vnd_per_kg(price, **self.domestic).as_tuple(), price.as_tuple())

    def test_domestic_price_does_not_use_an_optional_valid_rate(self):
        price = Decimal("115000.1250")
        self.assertEqual(convert_price_to_vnd_per_kg(price, fx_vnd_per_usd=self.rate, **self.domestic), price)

    def test_futures_usd_per_tonne(self):
        # 4200 USD costs 109326000 VND and another 0.50 USD costs 13015 VND per tonne.
        self.assertEqual(
            convert_price_to_vnd_per_kg(Decimal("4200.50"), fx_vnd_per_usd=self.rate, **self.futures),
            Decimal("109339.015"),
        )

    def test_ico_cents_per_lb_to_usd_per_kg(self):
        self.assertEqual(ico_cents_per_lb_to_usd_per_kg(Decimal("45.359237")), Decimal("1"))
        # Independent integer ratio: 156840000 / 45359237, rounded to 34 significant digits.
        self.assertEqual(
            ico_cents_per_lb_to_usd_per_kg(Decimal("156.8400")),
            Decimal("3.457730120107619976059121100295404"),
        )

    def test_ico_cents_per_lb_to_vnd_per_kg(self):
        self.assertEqual(
            convert_price_to_vnd_per_kg(Decimal("45.359237"), fx_vnd_per_usd=self.rate, **self.indicator),
            Decimal("26030"),
        )
        # The exact ratio 4082545200000 / 45359237 is rounded only after applying FX.
        self.assertEqual(
            convert_price_to_vnd_per_kg(Decimal("156.8400"), fx_vnd_per_usd=self.rate, **self.indicator),
            Decimal("90004.71502640134797681892224068937"),
        )

    def test_republished_arabica_cents_per_lb_uses_its_futures_type(self):
        republished_futures = {
            "currency": "USD",
            "unit": "usd_cent_per_lb_futures",
            "price_type": "futures_republished",
        }
        self.assertEqual(
            convert_price_to_vnd_per_kg(
                Decimal("45.359237"), fx_vnd_per_usd=self.rate, **republished_futures
            ),
            Decimal("26030"),
        )

    def test_conversion_uses_its_own_decimal_context(self):
        with localcontext() as context:
            context.prec = 6
            context.rounding = ROUND_UP
            context.traps[Inexact] = True
            actual = convert_price_to_vnd_per_kg(Decimal("156.8400"), fx_vnd_per_usd=self.rate, **self.indicator)
        self.assertEqual(actual, Decimal("90004.71502640134797681892224068937"))

    def test_foreign_prices_require_fx(self):
        for metadata in (self.futures, self.indicator):
            with self.subTest(unit=metadata["unit"]):
                with self.assertRaises(PriceConversionError) as error:
                    convert_price_to_vnd_per_kg(Decimal("100"), **metadata)
                self.assertEqual(error.exception.code, "missing_exchange_rate")

    def test_invalid_prices_are_rejected(self):
        for invalid in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("sNaN"),
                        Decimal("Infinity"), Decimal("-Infinity"), "bad", "150", 1.5, 1, True, None):
            with self.subTest(price=invalid):
                with self.assertRaises(PriceConversionError) as error:
                    convert_price_to_vnd_per_kg(invalid, **self.domestic)
                self.assertEqual(error.exception.code, "invalid_price")
                with self.assertRaises(PriceConversionError) as error:
                    ico_cents_per_lb_to_usd_per_kg(invalid)
                self.assertEqual(error.exception.code, "invalid_price")

    def test_invalid_exchange_rates_are_rejected_even_if_optional(self):
        for invalid in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity"), "bad", "26030", 1.5):
            for metadata in (self.domestic, self.futures, self.indicator):
                with self.subTest(rate=invalid, unit=metadata["unit"]):
                    with self.assertRaises(PriceConversionError) as error:
                        convert_price_to_vnd_per_kg(Decimal("100"), fx_vnd_per_usd=invalid, **metadata)
                    self.assertEqual(error.exception.code, "invalid_exchange_rate")

    def test_unsupported_or_mismatched_metadata_is_rejected(self):
        for metadata, code in (
            ({"currency": "EUR"}, "unsupported_currency"),
            ({"currency": "VND"}, "unsupported_currency"),
            ({"unit": "USD/lb"}, "unsupported_unit"),
            ({"price_type": "futures_republished"}, "unsupported_price_type"),
        ):
            with self.subTest(metadata=metadata):
                with self.assertRaises(PriceConversionError) as error:
                    convert_price_to_vnd_per_kg(Decimal("100"), **(self.indicator | metadata))
                self.assertEqual(error.exception.code, code)

    def test_out_of_range_arithmetic_uses_the_service_error(self):
        with self.assertRaises(PriceConversionError) as error:
            convert_price_to_vnd_per_kg(Decimal("1e999999"), fx_vnd_per_usd=self.rate, **self.futures)
        self.assertEqual(error.exception.code, "conversion_out_of_range")
