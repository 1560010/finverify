from typer.testing import CliRunner

from finverify.cli import app

runner = CliRunner()


def test_check_command_still_registered() -> None:
    result = runner.invoke(app, ["check", "--help"])
    assert result.exit_code == 0
    assert "--ticker" in result.stdout


def test_serve_command_registered() -> None:
    result = runner.invoke(app, ["serve", "--help"])
    assert result.exit_code == 0
    assert "--port" in result.stdout
