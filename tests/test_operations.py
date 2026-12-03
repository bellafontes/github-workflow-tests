import pytest

from pocketcalc import add, divide, multiply, power, subtract


def test_arithmetic():
    assert add(2, 3) == 5
    assert subtract(2, 3) == -1
    assert multiply(2, 3) == 6
    assert divide(3, 2) == 1.5


def test_power():
    assert power(2, 10) == 1024
    assert power(4, 0.5) == 2


def test_divide_by_zero():
    with pytest.raises(ZeroDivisionError):
        divide(1, 0)
