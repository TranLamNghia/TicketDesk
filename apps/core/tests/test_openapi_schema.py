import yaml
from django.core.management import call_command


def _generate_schema(tmp_path):
    schema_file = tmp_path / "schema.yml"
    # --fail-on-warn: a view the generator cannot describe fails the test.
    call_command(
        "spectacular", "--file", str(schema_file), "--validate", "--fail-on-warn"
    )
    return yaml.safe_load(schema_file.read_text(encoding="utf-8"))


def _request_fields(schema, path):
    body = schema["paths"][path]["post"]["requestBody"]["content"]["application/json"]
    name = body["schema"]["$ref"].rsplit("/", 1)[-1]
    return set(schema["components"]["schemas"][name]["required"])


def test_schema_documents_every_operation_with_a_tag_and_summary(tmp_path):
    schema = _generate_schema(tmp_path)

    for path, operations in schema["paths"].items():
        for method, operation in operations.items():
            assert operation.get("summary"), f"{method.upper()} {path} has no summary"
            assert operation.get("tags") != ["v1"], f"{method.upper()} {path} untagged"


def test_schema_shows_request_body_of_ticket_actions(tmp_path):
    schema = _generate_schema(tmp_path)

    assert _request_fields(schema, "/api/v1/tickets/{id}/assign/") == {"support_id"}
    assert _request_fields(schema, "/api/v1/tickets/{id}/reassign/") == {
        "received_by",
        "reason",
    }
    assert _request_fields(schema, "/api/v1/tickets/{id}/reject/") == {"reason"}
    assert _request_fields(schema, "/api/v1/tickets/{id}/reopen/") == {"reason"}


def test_schema_describes_excel_export_as_a_file(tmp_path):
    schema = _generate_schema(tmp_path)

    content = schema["paths"]["/api/v1/tickets/export-excel/"]["get"]["responses"][
        "200"
    ]["content"]

    assert list(content) == [
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ]
