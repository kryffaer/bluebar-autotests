import re
from decimal import Decimal
from email import policy
from email.parser import BytesParser
from urllib.parse import parse_qs, urljoin

from playwright.sync_api import expect

from ui.base_element import BaseElement


PRODUCT = "Klein Pinless Moisture Meter"
PRODUCT_PATH = "/product/klein-pinless-moisture-meter/"
CHECKOUT_PATH = "/shop/checkout/"
EMAIL = "checkout@example.invalid"
ORDER_NUMBER = "2026001"
MONEY = re.compile(r"\$\s*([\d,]+\.\d{2})")


class LoginBlocked(RuntimeError):
    pass


class Shop:
    def __init__(self, page, url):
        self.page = page
        self.url = url

    def open(self, path):
        self.page.goto(self.url + path, wait_until="commit")

    def element(self, selector):
        return BaseElement(self.page.locator(selector))

    def login(self, email, password):
        self.open("/shop/my-account/")
        form = self.page.locator("form.woocommerce-form-login")
        username = self.element("form.woocommerce-form-login input[name=username]")
        password_field = self.element("form.woocommerce-form-login input[name=password]")
        for _ in range(2):
            username.fill(email)
            password_field.fill(password)
            if form.locator("input[name=username]").input_value() == email and (
                form.locator("input[name=password]").input_value() == password
            ):
                break
        else:
            raise AssertionError("Login form cleared its fields before submission")
        self.element("button[name=login]").click()
        denial = self.page.get_by_text("This request has been blocked by Patchstack.", exact=False)
        if denial.is_visible():
            raise LoginBlocked("Blue Bar Industries blocked the login request with Patchstack")

    def verify_account(self, email):
        nav = self.page.locator(".woocommerce-MyAccount-navigation")
        expect(nav).to_be_visible()
        nav.locator("a[href*='edit-account']").click()
        self.page.wait_for_function(
            "email => document.querySelector('#account_email')?.value === email", arg=email
        )

    def verify_rejected(self, kind):
        error = self.page.locator(".woocommerce-error:visible").first
        empty_field = {"empty-email": "#username", "empty-password": "#password"}.get(kind)
        invalid = self.page.locator(f"form.woocommerce-form-login {empty_field}:invalid") if empty_field else None
        if invalid is not None:
            expect(error.or_(invalid).first).to_be_visible()
        else:
            expect(error).to_be_visible()
        if error.is_visible():
            pattern = {
                "empty-email": r"username|email",
                "empty-password": r"password",
            }.get(kind, r"unknown|invalid|incorrect|registered|not found|password|login")
            assert re.search(pattern, error.inner_text(), re.I), "Unexpected sign-in error"
        else:
            assert invalid.evaluate("(field) => field.validity.valueMissing"), "Expected a required-field error"
        expect(self.page.locator("button[name=login]")).to_be_visible()
        expect(self.page.locator(".woocommerce-MyAccount-navigation")).to_have_count(0)

    def catalog(self):
        self.open("/product-category/tools/")
        expect(self.page.locator("body")).to_contain_text("Quality Trade Tools")
        expect(self.page.locator("a[href*='/product-category/tools/pliers/']:visible").first).to_be_visible()

    def product(self):
        self.open(PRODUCT_PATH)
        expect(self.page.locator("h1.product_title")).to_have_text(PRODUCT)
        expect(self.page.locator(".sku:visible").first).to_have_text("ET140")
        expect(self.page.locator("button[name='add-to-cart']:visible").first).to_be_enabled()
        return self.amount(self.page.locator(".price .amount:visible").first)

    def row(self):
        return self.page.locator(".cart_item").filter(has=self.page.locator("input.qty"))

    def add(self):
        price = self.product()
        # Allow the store's initial guest-session reload to settle.
        self.page.wait_for_load_state("domcontentloaded")
        self.page.wait_for_timeout(2000)
        self.page.locator("button[name='add-to-cart']:visible").first.click()
        expect(self.page.locator(".woocommerce-message").first).to_contain_text(PRODUCT, timeout=30_000)
        self.open("/cart/")
        expect(self.row()).to_have_count(1)
        expect(self.row()).to_contain_text(PRODUCT)
        expect(self.row().locator("input.qty")).to_have_value("1")
        assert self.amount(self.row().locator(".product-price .amount").first) == price
        assert self.amount(self.row().locator(".product-subtotal .amount").first) == price
        return price

    def update_quantity(self):
        row = self.row()
        unit = self.amount(row.locator(".product-price .amount").first)
        qty = row.locator("input.qty")
        qty.press("ArrowUp")
        qty.press("Tab")
        update = self.page.locator("button[name=update_cart]:visible")
        if update.count():
            update.click()
        expect(row.locator(".product-subtotal .amount").first).to_contain_text(f"{unit * 2:.2f}")
        expect(qty).to_have_value("2")

    def remove(self):
        self.row().locator("a.remove").click()
        expect(self.row()).to_have_count(0)
        expect(self.page.locator("form.checkout")).to_have_count(0)

    def verify_checkout(self, subtotal):
        expect(self.page).to_have_url(re.compile(r"/shop/checkout/?$"))
        expect(self.page.locator("form.checkout")).to_be_visible()
        summary = self.page.locator(".woocommerce-checkout-review-order-table")
        expect(summary.locator(".cart_item")).to_have_count(1)
        expect(summary.locator(".cart_item")).to_contain_text(PRODUCT)
        expect(summary.locator(".product-quantity")).to_contain_text("1")
        assert self.amount(summary.locator(".cart-subtotal .amount").first) == subtotal

    def mock_order(self):
        form_url = self.url + CHECKOUT_PATH
        form = self.page.locator("form.checkout")
        assert urljoin(self.page.url, form.get_attribute("action")) == form_url
        ajax_url = self.url + "/?wc-ajax="
        confirmation = form_url + f"order-received/{ORDER_NUMBER}/"
        captured = []
        confirmation_html = (
            f"<h1>Simulated order confirmation</h1><p>Test order: {ORDER_NUMBER}</p>"
        )
        review = self.page.evaluate("""() => {
            const fragments = {};
            for (const css of ['.woocommerce-checkout-payment', '.woocommerce-checkout-review-order-table']) {
                const copy = document.querySelector(css)?.cloneNode(true);
                if (!copy) continue;
                copy.querySelectorAll('.blockUI').forEach(node => node.remove());
                for (const option of copy.querySelectorAll('input[name=payment_method]')) {
                    option.toggleAttribute('checked', option.value === 'bacs');
                }
                fragments[css] = copy.outerHTML;
            }
            return {result:'success', messages:'', reload:false, fragments};
        }""")

        def intercept(route):
            request = route.request
            if request.method == "POST" and request.url in (form_url, ajax_url + "checkout"):
                captured.append(self.form_fields(request))
                if request.is_navigation_request():
                    route.fulfill(content_type="text/html; charset=utf-8", body=confirmation_html)
                else:
                    route.fulfill(json={"result": "success", "redirect": confirmation})
            elif request.method == "POST" and request.url == ajax_url + "update_order_review":
                route.fulfill(json=review)
            elif request.method == "GET" and request.url == confirmation:
                route.fulfill(content_type="text/html; charset=utf-8",
                              body=confirmation_html)
            else:
                route.abort()

        # Isolate the remainder of checkout before input can trigger network requests.
        self.page.context.route("**/*", intercept)
        self.page.context.route_web_socket("**/*", lambda socket: socket.close())

        fields = {
            "email": EMAIL, "first_name": "Test", "last_name": "Customer",
            "address_1": "1 Test Street", "city": "Brisbane", "postcode": "4000",
            "phone": "0400000000",
        }
        for name, value in fields.items():
            self.element(f"#billing_{name}").fill(value)
        self.page.locator("#billing_state").select_option("QLD", force=True)
        self.page.locator("label[for=payment_method_bacs]").click()
        expect(self.page.locator("#payment_method_bacs")).to_be_checked()
        terms = self.page.locator("#terms")
        if terms.is_visible():
            terms.check()
        self.page.locator("#place_order").click()
        expect(self.page.locator("h1")).to_have_text("Simulated order confirmation")
        expect(self.page.locator("p")).to_have_text(f"Test order: {ORDER_NUMBER}")

        assert len(captured) == 1, "Expected exactly one intercepted checkout POST"
        expected = {"billing_email": EMAIL, "billing_postcode": "4000",
                    "billing_state": "QLD", "payment_method": "bacs"}
        for field, value in expected.items():
            assert captured[0].get(field) == [value], f"Unexpected value for {field}"

    @staticmethod
    def form_fields(request):
        content_type = request.headers.get("content-type", "")
        if content_type.startswith("multipart/form-data"):
            message = BytesParser(policy=policy.default).parsebytes(
                ("Content-Type: " + content_type + "\r\nMIME-Version: 1.0\r\n\r\n").encode()
                + (request.post_data_buffer or b"")
            )
            fields = {}
            for part in message.iter_parts():
                name = part.get_param("name", header="content-disposition")
                fields.setdefault(name, []).append(part.get_content())
            return fields
        return parse_qs(request.post_data or "")

    @staticmethod
    def amount(locator):
        expect(locator).to_contain_text(MONEY)
        match = MONEY.search(locator.inner_text())
        return Decimal(match[1].replace(",", ""))


