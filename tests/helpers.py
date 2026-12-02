"""A tiny test client: sends requests straight into the WSGI app and keeps cookies,
like a browser would. Standard library only."""
import io
import re
from http.cookies import SimpleCookie
from urllib.parse import urlencode
from wsgiref.util import setup_testing_defaults


class Result:
    def __init__(self, status, headers, body):
        self.status_code = int(status.split()[0])
        self.headers = headers
        self.text = body

    def header(self, name):
        return [v for k, v in self.headers if k.lower() == name.lower()]


class Client:
    def __init__(self, app):
        self.app = app
        self.cookies = {}

    def request(self, method, path, data=None):
        body = urlencode(data or {}).encode()
        environ = {}
        setup_testing_defaults(environ)
        environ.update({
            "REQUEST_METHOD": method, "PATH_INFO": path.split("?")[0],
            "QUERY_STRING": path.split("?", 1)[1] if "?" in path else "",
            "CONTENT_LENGTH": str(len(body)), "CONTENT_TYPE": "application/x-www-form-urlencoded",
            "wsgi.input": io.BytesIO(body),
        })
        if self.cookies:
            environ["HTTP_COOKIE"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        captured = {}

        def start_response(status, headers):
            captured["status"], captured["headers"] = status, headers

        text = b"".join(self.app(environ, start_response)).decode()
        result = Result(captured["status"], captured["headers"], text)
        for raw in result.header("Set-Cookie"):
            c = SimpleCookie(raw)
            for name, morsel in c.items():
                if morsel["max-age"] == "0" or morsel.value == "":
                    self.cookies.pop(name, None)
                else:
                    self.cookies[name] = morsel.value
        return result

    def get(self, path):
        return self.request("GET", path)

    def post(self, path, data=None):
        return self.request("POST", path, data)

    # convenience
    def csrf(self):
        page = self.get("/dashboard").text
        m = re.search(r'name="csrf" value="([^"]+)"', page)
        return m.group(1) if m else ""

    def signup(self, email="ana@example.com", password="correct-horse-1"):
        return self.post("/signup", {"email": email, "password": password})

    def login(self, email="ana@example.com", password="correct-horse-1"):
        return self.post("/login", {"email": email, "password": password})

    def expense_form(self, amount, note="", category="auto", spent_on="2026-11-30"):
        """The exact fields the dashboard form would send, including its one-time request_id."""
        page = self.get("/dashboard").text
        csrf = re.search(r'name="csrf" value="([^"]+)"', page).group(1)
        request_id = re.search(r'name="request_id" value="([^"]+)"', page).group(1)
        return {"csrf": csrf, "request_id": request_id, "amount": amount, "note": note,
                "category": category, "spent_on": spent_on}

    def add(self, amount, note="", category="auto", spent_on="2026-11-30"):
        return self.post("/expenses", self.expense_form(amount, note, category, spent_on))

    def set_name(self, name):
        return self.post("/account/name", {"csrf": self.csrf(), "display_name": name})

    def change_password(self, current, new, confirm=None):
        return self.post("/account/password", {"csrf": self.csrf(), "current_password": current,
                                                "new_password": new,
                                                "confirm_password": new if confirm is None else confirm})

    def logout(self):
        return self.post("/logout", {"csrf": self.csrf()})
