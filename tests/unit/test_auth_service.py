from services.auth_service import hash_password, register_user, verify_password


def test_password_hash_verifies_only_the_original_password() -> None:
    encoded = hash_password("un-mot-de-passe-solide")

    assert verify_password("un-mot-de-passe-solide", encoded)
    assert not verify_password("autre-mot-de-passe", encoded)
    assert not verify_password("anything", "invalid-hash")


def test_registration_rejects_short_password(session) -> None:
    try:
        register_user(session, "personne@example.com", "short")
    except ValueError as exc:
        assert "12 caractères" in str(exc)
    else:
        raise AssertionError("A short password should be rejected.")
