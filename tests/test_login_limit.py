"""The login rate limit counts sign-in attempts, not page views."""


def test_viewing_the_login_page_is_not_rate_limited(client):
    for _ in range(8):
        assert client.get('/auth/login').status_code == 200


def test_sign_in_attempts_are_limited_to_five_per_minute(client):
    statuses = [
        client.post('/auth/login', data={'username': 'employee', 'password': 'wrong'}).status_code
        for _ in range(6)
    ]

    assert 429 not in statuses[:5]
    assert statuses[5] == 429


def test_admin_pages_are_not_held_to_the_login_limit(client, login_as):
    login_as(client, 'admin')

    for _ in range(8):
        assert client.get('/auth/users').status_code == 200
