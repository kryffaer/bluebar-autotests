import allure
import pytest

from core.reporting import step
from ui.shop import LoginBlocked, Shop


def sign_in(shop, email, password):
    try:
        shop.login(email, password)
    except LoginBlocked as blocked:
        pytest.skip(str(blocked))


@allure.title("PY-A01 | Successful login")
def test_valid_login(page, config):
    allure.dynamic.parameter("Case ID", "PY-A01")
    if not (config.email and config.password):
        pytest.skip("Set TEST_EMAIL and TEST_PASSWORD for the dedicated account")
    shop = Shop(page, config.url)
    with step("Sign in and verify the email shown in the profile"):
        sign_in(shop, config.email, config.password)
        shop.verify_account(config.email)


@pytest.mark.parametrize("case_id,title,kind", [
    ("PY-A02", "Empty identifier", "empty-email"),
    ("PY-A03", "Empty password", "empty-password"),
    ("PY-A04", "Malformed email", "malformed"),
    ("PY-A05", "Unknown account", "unknown"),
    ("PY-A06", "Incorrect password", "wrong-password"),
], ids=["PY-A02", "PY-A03", "PY-A04", "PY-A05", "PY-A06"])
def test_invalid_login(page, config, case_id, title, kind):
    allure.dynamic.title(f"{case_id} | {title}")
    if kind == "wrong-password" and not config.email:
        pytest.skip("Set TEST_EMAIL for the dedicated account")
    email = {
        "empty-email": "", "malformed": "invalid@@example.invalid",
        "wrong-password": config.email,
    }.get(kind, "bluebar-ui-check@example.invalid")
    password = "" if kind == "empty-password" else "Invalid-QA-2026!"
    shop = Shop(page, config.url)
    with step("Submit invalid sign-in and verify rejection"):
        sign_in(shop, email, password)
        shop.verify_rejected(kind)


@allure.title("PY-C01 | Trade tools catalog")
def test_catalog(page, config):
    allure.dynamic.parameter("Case ID", "PY-C01")
    with step("Open the trade tools category and verify navigation"):
        Shop(page, config.url).catalog()


@allure.title("PY-C02 | Moisture meter product details")
def test_product(page, config):
    allure.dynamic.parameter("Case ID", "PY-C02")
    with step("Verify the product title, SKU, price and availability"):
        Shop(page, config.url).product()


@allure.title("PY-B01 | Add product to cart")
def test_add(page, config):
    allure.dynamic.parameter("Case ID", "PY-B01")
    with step("Add one moisture meter and verify the cart line"):
        Shop(page, config.url).add()


@allure.title("PY-B02 | Update cart quantity")
def test_quantity(page, config):
    allure.dynamic.parameter("Case ID", "PY-B02")
    shop = Shop(page, config.url)
    with step("Add one item, change quantity to two and verify the subtotal"):
        shop.add()
        shop.update_quantity()


@allure.title("PY-B03 | Remove cart item")
def test_remove(page, config):
    allure.dynamic.parameter("Case ID", "PY-B03")
    shop = Shop(page, config.url)
    with step("Remove the only item and verify checkout is unavailable"):
        shop.add()
        shop.remove()


@allure.title("PY-E01 | Checkout with mocked order response")
def test_order(page, config):
    allure.dynamic.parameter("Case ID", "PY-E01")
    allure.dynamic.parameter("Order backend", "Playwright mock")
    shop = Shop(page, config.url)
    with step("Add the Klein ET140 to the real cart and verify its price"):
        subtotal = shop.add()
    with step("Verify the live checkout summary"):
        shop.verify_checkout(subtotal)
    with step("Intercept checkout POST and check the simulated confirmation"):
        shop.mock_order()

