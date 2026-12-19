import unittest
from decimal import Decimal
from economics import budget
def example(**kwargs):
    d=dict(musicians=8,concerts=6,days=9,paid_people=9,fee_per_musician_concert="100",room_per_person_night="40",nights=8,food_per_person_day="25",transport_total="1500",other_costs="900",venue_cost_per_concert="200",ticket_price="20",ticket_fee_fraction="0.05",tax_reserve_fraction="0",capacity=150,expected_paid_audience=100)
    d.update(kwargs)
    return budget(**d)
class Tests(unittest.TestCase):
    def test_cost_and_break_even(self):
        r=example()
        self.assertEqual(r["cost"],Decimal("13305"))
        self.assertEqual(r["break_even_audience_per_concert"],117)
        self.assertEqual(r["expected"]["balance"],Decimal("-1905"))
    def test_downside(self):
        self.assertEqual(example()["downside_half_expected"]["balance"],Decimal("-7605"))
    def test_guarantee(self):
        self.assertEqual(example(guaranteed_fee_total="13305")["break_even_audience_per_concert"],0)
    def test_no_sales(self):
        self.assertEqual(example(ticket_price="0")["break_even_audience_per_concert"],None)
    def test_capacity(self):
        self.assertFalse(example(capacity=100)["feasible_at_capacity"])
    def test_bad_values(self):
        for args in ({"ticket_price":20.1},{"paid_people":3},{"ticket_fee_fraction":"1"},{"expected_paid_audience":151}):
            with self.assertRaises(ValueError):example(**args)
if __name__=="__main__":unittest.main()
