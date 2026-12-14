"""Deterministic EUR touring scenario, not a quotation or guaranteed receipts."""
from decimal import Decimal, ROUND_CEILING
D=Decimal
def money(x):
    if isinstance(x,bool) or isinstance(x,float): raise ValueError("USE_DECIMAL_OR_STRING")
    n=D(x)
    if not n.is_finite() or n<0: raise ValueError("NONNEGATIVE_FINITE_REQUIRED")
    return n
def budget(*,musicians,concerts,days,paid_people,fee_per_musician_concert,room_per_person_night,nights,food_per_person_day,transport_total,other_costs,venue_cost_per_concert,ticket_price,ticket_fee_fraction,tax_reserve_fraction,capacity,expected_paid_audience,guaranteed_fee_total="0",ticket_share_fraction="1"):
    counts=[musicians,concerts,days,paid_people,nights,capacity,expected_paid_audience]
    if any(type(x) is not int or x<0 for x in counts) or min(musicians,concerts,days,paid_people,capacity)<1 or paid_people<musicians or expected_paid_audience>capacity:
        raise ValueError("COUNTS_INVALID")
    f,t,s=map(money,(ticket_fee_fraction,tax_reserve_fraction,ticket_share_fraction))
    if any(x>1 for x in (f,t,s)) or f+t>=1:raise ValueError("FRACTIONS_INVALID")
    p=money(ticket_price)
    cost=(musicians*concerts*money(fee_per_musician_concert)+paid_people*nights*money(room_per_person_night)+paid_people*days*money(food_per_person_day)+money(transport_total)+money(other_costs)+concerts*money(venue_cost_per_concert))
    guarantee=money(guaranteed_fee_total)
    unit=p*(1-f-t)*s
    def result(a):
        ticket=unit*concerts*a
        return {"ticket_receipts":ticket,"guaranteed_fee_assumed":guarantee,"balance":ticket+guarantee-cost}
    minimum=max(cost-guarantee,D(0))
    need=0 if minimum==0 else int((minimum/(concerts*unit)).to_integral_value(rounding=ROUND_CEILING)) if unit else None
    return {"cost":cost,"net_per_paid_ticket":unit,"break_even_audience_per_concert":need,
      "feasible_at_capacity":need is not None and need<=capacity,"expected":result(expected_paid_audience),
      "downside_half_expected":result(expected_paid_audience//2),"zero_ticket_sales":result(0),
      "full_capacity":result(capacity),"assumptions":"Illustrative input only; guarantee must be independently verified and not counted again in ticket receipts. No donations or merchandise assumed; tax reserve is not legal tax advice."}
