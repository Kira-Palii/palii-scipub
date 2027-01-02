from typing import Any

import pytest
from fastapi.testclient import TestClient

NEW = {"title": "  Lead   PYTHON Methods ", "author": "Nova", "year": 2025, "category": "cs.SE"}


def titles(response: Any) -> list[str]:
    return [item["title"] for item in response.json()["items"]]


def test_health_counts_publications(filled: TestClient) -> None:
    response = filled.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "publications": 5}


def test_empty_list(client: TestClient) -> None:
    response = client.get("/publications")
    assert response.status_code == 200
    assert response.json() == {"items": [], "total": 0, "limit": 20, "offset": 0}


def test_item_has_expected_shape(filled: TestClient) -> None:
    assert filled.get("/publications").json()["items"][0] == {
        "id": 1,
        "title": "deep learning",
        "author": "Ivanenko",
        "year": 2024,
        "category": "cs.LG",
    }


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"category": "cs.LG"}, ["deep learning", "graph networks", "federated learning"]),
        ({"min_year": 2022}, ["deep learning", "qubits", "protein folding"]),
        ({"category": "cs.LG", "min_year": 2020}, ["deep learning"]),
        ({"category": "cs.XX"}, []),
    ],
)
def test_filters(filled: TestClient, params: dict[str, Any], expected: list[str]) -> None:
    response = filled.get("/publications", params=params)
    assert titles(response) == expected
    assert response.json()["total"] == len(expected)


def test_limit_cuts_page_but_not_total(filled: TestClient) -> None:
    response = filled.get("/publications", params={"limit": 2})
    assert titles(response) == ["deep learning", "graph networks"]
    assert response.json()["total"] == 5


def test_offset_moves_window(filled: TestClient) -> None:
    response = filled.get("/publications", params={"limit": 2, "offset": 4})
    assert titles(response) == ["protein folding"]


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("limit", 0),
        ("limit", 101),
        ("limit", "many"),
        ("offset", -1),
        ("min_year", 1),
        ("min_year", 3000),
    ],
)
def test_invalid_parameter_is_422(client: TestClient, name: str, value: object) -> None:
    response = client.get("/publications", params={name: str(value)})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["query", name]


def test_get_one(filled: TestClient) -> None:
    response = filled.get("/publications/4")
    assert response.status_code == 200
    assert response.json()["title"] == "qubits"


def test_get_missing_is_404(filled: TestClient) -> None:
    response = filled.get("/publications/999")
    assert response.status_code == 404
    assert response.json() == {"detail": "публікації 999 не існує"}


@pytest.mark.parametrize("value", ["abc", "0", "99999999999999999999"])
def test_invalid_id_is_422(client: TestClient, value: str) -> None:
    assert client.get(f"/publications/{value}").status_code == 422


def test_create_normalizes_title(client: TestClient) -> None:
    response = client.post("/publications", json=NEW)
    assert response.status_code == 201
    created = response.json()
    assert created["title"] == "lead python methods"
    assert client.get(f"/publications/{created['id']}").json() == created


def test_duplicate_is_409(client: TestClient) -> None:
    client.post("/publications", json=NEW)
    response = client.post("/publications", json=NEW | {"title": "LEAD python METHODS"})
    assert response.status_code == 409
    assert client.get("/health").json()["publications"] == 1


@pytest.mark.parametrize(
    ("field", "value"),
    [("title", "   "), ("author", ""), ("year", 1), ("year", "n.d."), ("unknown", 1)],
)
def test_invalid_body_is_422(client: TestClient, field: str, value: object) -> None:
    response = client.post("/publications", json=NEW | {field: value})
    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", field]


def test_category_stats(filled: TestClient) -> None:
    response = filled.get("/stats/categories", params={"limit": 1})
    assert response.json() == [{"category": "cs.LG", "publications": 3}]


def test_category_stats_limit_is_checked(client: TestClient) -> None:
    assert client.get("/stats/categories", params={"limit": 0}).status_code == 422


def test_openapi_contract(client: TestClient) -> None:
    contract = client.get("/openapi.json").json()
    assert contract["info"]["title"] == "SciPub API"
    assert set(contract["paths"]) == {
        "/health",
        "/publications",
        "/publications/{publication_id}",
        "/stats/categories",
    }
    assert {"201", "409", "422"} <= set(contract["paths"]["/publications"]["post"]["responses"])


def test_docs_page_opens(client: TestClient) -> None:
    assert client.get("/docs").status_code == 200
