from importlib.metadata import version


def test_package_exposes_installed_version():
    import chasqui

    assert chasqui.__version__ == version("chasqui")
