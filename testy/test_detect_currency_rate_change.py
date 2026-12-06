import pytest

from decimal import Decimal
from skrypty.detect_currency_rate_change import (
    calculate_change,
    is_alert,
    detect_change,
    detect_alerts,
    build_issue_title,
    build_issue_body,
    issue_exists,
    create_issue,
    github_request,
    main
)
from unittest.mock import Mock, patch, mock_open
from urllib.error import HTTPError

from skrypty import detect_currency_rate_change as alerts_module

# Positive change
def test_calculate_change_positive():
    previous_rate = Decimal("4.00")
    current_rate = Decimal("4.08")

    result = calculate_change(previous_rate, current_rate)

    assert result == Decimal("2.00")

# Zero previous rate
def test_calculate_change_zero():

    previous_rate = Decimal("0")
    current_rate = Decimal("4.00")

    with pytest.raises(ValueError):
        calculate_change(previous_rate, current_rate)

def test_is_alert_positive():
    assert is_alert(Decimal("2.0")) is True


def test_is_alert_negative():
    assert is_alert(Decimal("-2.0")) is True


def test_is_alert_below_threshold():
    assert is_alert(Decimal("0.5")) is False


def test_is_alert_exact_threshold():
    assert is_alert(Decimal("1.0")) is False


def test_is_alert_negative_threshold():
    assert is_alert(Decimal("-1.0")) is False


def test_is_alert_zero():
    assert is_alert(Decimal("0")) is False

# Alert detected
def test_detect_change_alert(tmp_path, monkeypatch):
    
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"

    file.write_text(
        "2026-12-03,4.0000\n"
        "2026-12-04,4.0800\n",
        encoding="utf-8"
    )

    
    result = detect_change("EUR")

    
    assert result is not None
    assert result["currency"] == "EUR"
    assert result["date"] == "2026-12-04"
    assert result["change"] == Decimal("2.0")


# Change below threshold
def test_detect_change_no_alert(tmp_path, monkeypatch):
    
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"

    file.write_text(
        "2026-12-03,4.0000\n"
        "2026-12-04,4.0200\n",
        encoding="utf-8"
    )

    
    result = detect_change("EUR")

    
    assert result is None


# Missing CSV file
def test_detect_change_missing_file(tmp_path, monkeypatch):
    
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)

    
    result = detect_change("EUR")

    
    assert result is None


# Insufficient historical data
def test_detect_change_single_record(tmp_path, monkeypatch):
    
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"
    file.write_text("2026-12-04,4.0000\n", encoding="utf-8")

    
    result = detect_change("EUR")

    
    assert result is None


# Unsorted historical data
def test_detect_change_unsorted_history(tmp_path, monkeypatch):
    
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)

    file = tmp_path / "eur.csv"

    file.write_text(
        "2026-12-04,4.0800\n"
        "2026-12-02,4.0100\n"
        "2026-12-03,4.0000\n",
        encoding="utf-8"
    )

    
    result = detect_change("EUR")

    
    assert result["date"] == "2026-12-04"
    assert result["previous_date"] == "2026-12-03"
    assert result["change"] == Decimal("2.0")


# Multiple alerts detected
def test_detect_alerts_multiple(monkeypatch):
    
    eur_alert = {"currency": "EUR"}
    gbp_alert = {"currency": "GBP"}

    mock_detect = Mock(
        side_effect=[eur_alert, None, gbp_alert]
    )

    monkeypatch.setattr(
        alerts_module,
        "detect_change",
        mock_detect
    )

    
    result = detect_alerts()

    
    assert result == [eur_alert, gbp_alert]
    assert mock_detect.call_count == 3


# No alerts detected
def test_detect_alerts_empty(monkeypatch):
    
    mock_detect = Mock(return_value=None)

    monkeypatch.setattr(
        alerts_module,
        "detect_change",
        mock_detect
    )

    
    result = detect_alerts()

    
    assert result == []
    assert mock_detect.call_count == 3

@pytest.fixture
def sample_alert():
    return {
        "currency": "EUR",
        "date": "2026-12-04",
        "previous_date": "2026-12-03",
        "previous_rate": "4.0000",
        "current_rate": "4.0800",
        "change": Decimal("2.0")
    }


# Correct issue title
def test_build_issue_title(sample_alert):
    
    result = build_issue_title(sample_alert)

    
    assert result == "Currency Alert: EUR (2026-12-04)"


# Correct issue body
def test_build_issue_body(sample_alert):
    
    result = build_issue_body(sample_alert)

    
    assert "EUR" in result
    assert "2026-12-03" in result
    assert "2026-12-04" in result
    assert "4.0000" in result
    assert "4.0800" in result
    assert "+2.00%" in result


def test_issue_exists_found(monkeypatch, sample_alert):
    
    monkeypatch.setenv(
        "GITHUB_REPOSITORY",
        "TheH3rmit/kursy-nbp"
    )

    mock_request = Mock(return_value=[
        {
            "title": build_issue_title(sample_alert),
            "state": "open"
        }
    ])

    monkeypatch.setattr(
        alerts_module,
        "github_request",
        mock_request
    )

    
    result = issue_exists(sample_alert)

    
    assert result is True

def test_issue_exists_not_found(monkeypatch, sample_alert):
    
    monkeypatch.setenv(
        "GITHUB_REPOSITORY",
        "TheH3rmit/kursy-nbp"
    )

    mock_request = Mock(return_value=[])

    monkeypatch.setattr(
        alerts_module,
        "github_request",
        mock_request
    )

    
    result = issue_exists(sample_alert)

    
    assert result is False


def test_issue_exists_closed(monkeypatch, sample_alert):
    
    monkeypatch.setenv(
        "GITHUB_REPOSITORY",
        "TheH3rmit/kursy-nbp"
    )

    mock_request = Mock(return_value=[
        {
            "title": build_issue_title(sample_alert),
            "state": "closed"
        }
    ])

    monkeypatch.setattr(
        alerts_module,
        "github_request",
        mock_request
    )

    
    result = issue_exists(sample_alert)

    
    assert result is True

    mock_request.assert_called_once_with(
        "GET",
        "/repos/TheH3rmit/kursy-nbp/issues"
        "?state=all&per_page=100&page=1"
    )



def test_issue_exists_pagination(monkeypatch, sample_alert):
    
    monkeypatch.setenv(
        "GITHUB_REPOSITORY",
        "TheH3rmit/kursy-nbp"
    )

    mock_request = Mock(side_effect=[
        [{"title": "Unrelated issue"}],
        [{"title": build_issue_title(sample_alert)}]
    ])

    monkeypatch.setattr(
        alerts_module,
        "github_request",
        mock_request
    )

    
    result = issue_exists(sample_alert)

    
    assert result is True
    assert mock_request.call_count == 2

    assert mock_request.call_args_list[0].args[1].endswith("page=1")
    assert mock_request.call_args_list[1].args[1].endswith("page=2")

def test_issue_exists_ignore_pull_requests(monkeypatch, sample_alert):
    
    monkeypatch.setenv(
        "GITHUB_REPOSITORY",
        "TheH3rmit/kursy-nbp"
    )

    mock_request = Mock(side_effect=[
        [
            {
                "title": build_issue_title(sample_alert),
                "pull_request": {}
            }
        ],
        []
    ])

    monkeypatch.setattr(
        alerts_module,
        "github_request",
        mock_request
    )

    
    result = issue_exists(sample_alert)

    
    assert result is False
    assert mock_request.call_count == 2



def test_create_issue(monkeypatch, sample_alert):
    
    monkeypatch.setenv(
        "GITHUB_REPOSITORY",
        "TheH3rmit/kursy-nbp"
    )

    response = {
        "number": 15,
        "html_url": "https://example.com/issues/15"
    }

    mock_request = Mock(return_value=response)

    monkeypatch.setattr(
        alerts_module,
        "github_request",
        mock_request
    )

    
    result = create_issue(sample_alert)

    
    mock_request.assert_called_once_with(
        "POST",
        "/repos/TheH3rmit/kursy-nbp/issues",
        {
            "title": build_issue_title(sample_alert),
            "body": build_issue_body(sample_alert)
        }
    )

    assert result == response


# GET request
def test_github_request_get(monkeypatch):
    
    monkeypatch.setenv("GITHUB_TOKEN", "fake-test-token")

    with patch(
        "skrypty.detect_currency_rate_change.urlopen",
        mock_open(read_data='[{"number": 1}]')
    ) as mock_urlopen:

        
        result = github_request("GET", "/repos/test/repo/issues")

        
        assert result == [{"number": 1}]

        request = mock_urlopen.call_args.args[0]

        assert request.get_method() == "GET"
        assert request.get_header("Authorization") == "Bearer fake-test-token"
        assert request.full_url == (
            "https://api.github.com/repos/test/repo/issues"
        )


# POST request
def test_github_request_post(monkeypatch):
    
    monkeypatch.setenv("GITHUB_TOKEN", "fake-test-token")

    payload = {"title": "Test alert"}

    with patch(
        "skrypty.detect_currency_rate_change.urlopen",
        mock_open(read_data='{"number": 15}')
    ) as mock_urlopen:

        
        result = github_request(
            "POST",
            "/repos/test/repo/issues",
            payload
        )

        
        assert result["number"] == 15

        request = mock_urlopen.call_args.args[0]

        assert request.get_method() == "POST"
        assert request.data == b'{"title": "Test alert"}'


# HTTP error
def test_github_request_http_error(monkeypatch):
    
    monkeypatch.setenv("GITHUB_TOKEN", "fake-test-token")

    error = HTTPError(
        url="https://api.github.com",
        code=403,
        msg="Forbidden",
        hdrs=None,
        fp=None
    )

    with patch(
        "skrypty.detect_currency_rate_change.urlopen",
        side_effect=error
    ):
        with pytest.raises(HTTPError) as exception:
            github_request("GET", "/repos/test/repo/issues")

    assert exception.value.code == 403

# No alerts
def test_main_no_alerts(monkeypatch):
    
    monkeypatch.setattr(
        alerts_module,
        "detect_alerts",
        Mock(return_value=[])
    )

    mock_exists = Mock()
    mock_create = Mock()

    monkeypatch.setattr(alerts_module, "issue_exists", mock_exists)
    monkeypatch.setattr(alerts_module, "create_issue", mock_create)

    
    main()

    
    mock_exists.assert_not_called()
    mock_create.assert_not_called()


# Issue already exists
def test_main_existing_issue(monkeypatch, sample_alert):
    
    monkeypatch.setattr(
        alerts_module,
        "detect_alerts",
        Mock(return_value=[sample_alert])
    )

    monkeypatch.setattr(
        alerts_module,
        "issue_exists",
        Mock(return_value=True)
    )

    mock_create = Mock()

    monkeypatch.setattr(
        alerts_module,
        "create_issue",
        mock_create
    )

    
    main()

    
    mock_create.assert_not_called()


# Create new issue
def test_main_create_issue(monkeypatch, sample_alert):
    
    monkeypatch.setattr(
        alerts_module,
        "detect_alerts",
        Mock(return_value=[sample_alert])
    )

    monkeypatch.setattr(
        alerts_module,
        "issue_exists",
        Mock(return_value=False)
    )

    mock_create = Mock(return_value={
        "html_url": "https://example.com/issues/15"
    })

    monkeypatch.setattr(
        alerts_module,
        "create_issue",
        mock_create
    )

    
    main()

    
    mock_create.assert_called_once_with(sample_alert)