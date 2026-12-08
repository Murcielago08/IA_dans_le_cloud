from subtitler.config import Settings, load_env_file


def test_env_file_fills_settings(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text(
        "# commentaire\n"
        "\n"
        "SUBTITLER_ADMIN_USERNAME=admin\n"
        'SUBTITLER_ADMIN_PASSWORD="mot de passe=secret"\n'
        "SUBTITLER_WORKERS = 4\n"
        "SUBTITLER_DEFAULT_LANGUAGE=fr\n"
        "ligne invalide\n",
        encoding="utf-8",
    )
    for name in ("SUBTITLER_ADMIN_USERNAME", "SUBTITLER_ADMIN_PASSWORD", "SUBTITLER_WORKERS"):
        # setenv puis delenv : monkeypatch efface en fin de test ce que le fichier a défini.
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    # Une variable définie dans le terminal l'emporte sur le fichier.
    monkeypatch.setenv("SUBTITLER_DEFAULT_LANGUAGE", "en")

    load_env_file(env_file)
    settings = Settings.from_env()

    assert settings.admin_username == "admin"
    assert settings.admin_password == "mot de passe=secret"
    assert settings.workers == 4
    assert settings.default_language == "en"


def test_missing_env_file_is_ignored(tmp_path):
    load_env_file(tmp_path / "absent.env")
