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

# Positive, negative or zero change
@pytest.mark.parametrize(
    "current, expected",
    [
        pytest.param("4.08", "2.00", id="increase"),
        pytest.param("3.92", "-2.00", id="decrease"),
        pytest.param("4.00", "0", id="unchanged"),
    ],
)
def test_calculate_change(current, expected):
    assert calculate_change(Decimal("4.00"), Decimal(current)) == Decimal(expected)


# Reject zero, negative and non-finite rates
@pytest.mark.parametrize(
    "previous, current",
    [
        pytest.param("0", "4.00", id="zero-previous"),
        pytest.param("4.00", "0", id="zero-current"),
        pytest.param("-4.00", "4.00", id="negative-previous"),
        pytest.param("4.00", "-4.00", id="negative-current"),
        pytest.param("NaN", "4.00", id="nan-previous"),
        pytest.param("4.00", "Infinity", id="infinite-current"),
    ],
)
def test_calculate_change_invalid(previous, current):
    with pytest.raises(ValueError):
        calculate_change(Decimal(previous), Decimal(current))


# Trigger an alert only when the absolute change exceeds 1%
@pytest.mark.parametrize(
    "change, expected",
    [
        ("2.0", True),
        ("-2.0", True),
        ("0.5", False),
        ("-0.5", False),
        ("1.0", False),
        ("-1.0", False),
        ("0", False),
    ],
)
def test_is_alert(change, expected):
    assert is_alert(Decimal(change)) is expected


# Detect an alert from the two latest rates, even in unsorted history
@pytest.mark.parametrize(
    "history, expected",
    [
        pytest.param("2026-12-03,4.0000\n2026-12-04,4.0800\n", "2.0", id="increase"),
        pytest.param("2026-12-03,4.0000\n2026-12-04,3.9200\n", "-2.0", id="decrease"),
        pytest.param(
            "2026-12-04,4.0800\n2026-12-02,4.0100\n2026-12-03,4.0000\n",
            "2.0",
            id="unsorted",
        ),
    ],
)
def test_detect_change_alert(tmp_path, monkeypatch, history, expected):
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)
    (tmp_path / "eur.csv").write_text(history, encoding="utf-8")

    result = detect_change("EUR")

    assert result is not None
    assert result["currency"] == "EUR"
    assert result["date"] == "2026-12-04"
    assert result["previous_date"] == "2026-12-03"
    assert result["change"] == Decimal(expected)


# No alert for missing or insufficient data or a change below the threshold
@pytest.mark.parametrize(
    "history",
    [
        pytest.param(None, id="missing-file"),
        pytest.param("", id="empty-file"),
        pytest.param("2026-12-04,4.0000\n", id="single-record"),
        pytest.param("2026-12-03,4.0000\n2026-12-04,4.0200\n", id="below-threshold"),
    ],
)
def test_detect_change_no_alert(tmp_path, monkeypatch, history):
    monkeypatch.setattr(alerts_module, "DATA_PATH", tmp_path)
    if history is not None:
        (tmp_path / "eur.csv").write_text(history, encoding="utf-8")

    assert detect_change("EUR") is None


# Collect multiple alerts or return an empty list
@pytest.mark.parametrize(
    "results, expected",
    [
        pytest.param(
            [{"currency": "EUR"}, None, {"currency": "GBP"}],
            [{"currency": "EUR"}, {"currency": "GBP"}],
            id="multiple",
        ),
        pytest.param([None, None, None], [], id="empty"),
    ],
)
def test_detect_alerts(monkeypatch, results, expected):
    mock_detect = Mock(side_effect=results)
    monkeypatch.setattr(alerts_module, "detect_change", mock_detect)

    assert detect_alerts() == expected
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


# Check both open and closed issues
@pytest.mark.parametrize("state", ["open", "closed"])
def test_issue_exists_matching_title(monkeypatch, sample_alert, state):
    monkeypatch.setenv("GITHUB_REPOSITORY", "TheH3rmit/kursy-nbp")
    issue = {"title": build_issue_title(sample_alert), "state": state}
    mock_request = Mock(return_value=[issue])
    monkeypatch.setattr(alerts_module, "github_request", mock_request)

    assert issue_exists(sample_alert) is True
    mock_request.assert_called_once_with(
        "GET",
        "/repos/TheH3rmit/kursy-nbp/issues?state=all&per_page=100&page=1",
    )


# Search all pages and ignore pull requests
@pytest.mark.parametrize(
    "pages, expected",
    [
        pytest.param([[]], False, id="not-found"),
        pytest.param(
            [[{"title": "Unrelated issue"}], [{"title": "Currency Alert: EUR (2026-12-04)"}]],
            True,
            id="second-page",
        ),
        pytest.param(
            [[{"title": "Currency Alert: EUR (2026-12-04)", "pull_request": {}}], []],
            False,
            id="ignore-pull-request",
        ),
    ],
)
def test_issue_exists_pagination(monkeypatch, sample_alert, pages, expected):
    monkeypatch.setenv("GITHUB_REPOSITORY", "TheH3rmit/kursy-nbp")
    mock_request = Mock(side_effect=pages)
    monkeypatch.setattr(alerts_module, "github_request", mock_request)

    assert issue_exists(sample_alert) is expected
    assert mock_request.call_count == len(pages)
    for page, request in enumerate(mock_request.call_args_list, start=1):
        assert request.args[1].endswith(f"page={page}")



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
