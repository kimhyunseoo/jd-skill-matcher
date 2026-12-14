from jdmatch.eligibility import judge
from jdmatch.schemas import Degree, Eligibility, EligibilityStatus as E, Profile

ME = Profile(target_role="AI Engineer", degree=Degree.bachelor, years=0)


def test_newcomer_ok():
    assert judge(ME, Eligibility(min_years=0, degree=Degree.bachelor)) == E.eligible


def test_years_too_high():
    assert judge(ME, Eligibility(min_years=3)) == E.ineligible


def test_degree_too_high():
    assert judge(ME, Eligibility(min_years=0, degree=Degree.master)) == E.ineligible


def test_years_unknown_is_unknown():
    assert judge(ME, Eligibility(degree=Degree.bachelor)) == E.unknown


def test_degree_unknown_but_years_ok():
    assert judge(ME, Eligibility(min_years=0)) == E.eligible
