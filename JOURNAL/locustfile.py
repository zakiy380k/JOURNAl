from locust import HttpUser, task, between

class WebsiteUser(HttpUser):
    wait_time = between(1, 3)  # пауза между действиями в секундах

    # Данные для логина (можно сделать несколько пользователей)
    def on_start(self):
        self.username = "testuser"
        self.password = "password123"

    @task
    def login(self):
        # Сначала GET для получения CSRF токена
        response = self.client.get("/accounts/login/", name="Login Page")
        csrf_token = self.get_csrf_token(response.text)

        # POST запрос для логина
        self.client.post(
            "/accounts/login/",
            data={
                "username": self.username,
                "password": self.password,
                "csrfmiddlewaretoken": csrf_token
            },
            headers={"Referer": "/accounts/login/"},
            name="Login Attempt"
        )

    # Вспомогательная функция для извлечения CSRF токена из HTML формы
    def get_csrf_token(self, html):
        import re
        match = re.search(r'name="csrfmiddlewaretoken" value="(.+?)"', html)
        if match:
            return match.group(1)
        return ""
