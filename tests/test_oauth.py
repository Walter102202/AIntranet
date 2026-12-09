"""OAuth sign-in: safe without configuration, correct once configured."""


def test_google_without_configuration_redirects_to_login(client):
    response = client.get('/auth/google')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/auth/login')


def test_microsoft_without_configuration_redirects_to_login(client):
    response = client.get('/auth/microsoft')

    assert response.status_code == 302
    assert response.headers['Location'].endswith('/auth/login')


def test_microsoft_scopes_are_accepted_by_msal(app):
    """MSAL adds openid, profile and offline_access itself and raises ValueError if they are passed."""
    reserved = {'openid', 'profile', 'offline_access'}
    assert not reserved & set(app.config['MICROSOFT_SCOPE'])
    assert 'User.Read' in app.config['MICROSOFT_SCOPE']
