"""Export selected Pydantic response schemas without importing the application."""

import json
from typing import override

from pydantic.json_schema import GenerateJsonSchema, models_json_schema

from api.bigitems import (
    ApiBigItem,
    ApiBigItemNew,
    ApiBigItemNewResponse,
    ApiBigItemResponse,
)
from api.bigloans import BigLoanCreation, BigLoanResponse, BigLoanStartClose
from api.info import ApiInfo
from api.items import (
    ApiItem,
    ApiItemCategory,
    ApiItemIDName,
    ApiItemLastSeenGroup,
    ApiItemLink,
    ApiItemNew,
    ApiItemNewResponse,
    ApiItemShort,
)
from api.ledger import ApiLedgerEntry
from api.loans import ApiLoan
from api.users import ApiUser, ApiUserHistoryLoan, ApiUserMailResult, ApiUserPreferences

# Add response models here as they are adopted by the WebUI.
RESPONSE_MODELS = (
    ApiBigItemResponse,
    ApiBigItem,
    ApiBigItemNew,
    ApiBigItemNewResponse,
    ApiInfo,
    ApiItemIDName,
    ApiItemShort,
    ApiItem,
    ApiItemNew,
    ApiItemNewResponse,
    ApiItemCategory,
    ApiItemLink,
    ApiItemLastSeenGroup,
    ApiLedgerEntry,
    ApiLoan,
    ApiUser,
    ApiUserHistoryLoan,
    ApiUserMailResult,
    ApiUserPreferences,
    BigLoanResponse,
    BigLoanCreation,
    BigLoanStartClose,
)


class TypeScriptSchemaGenerator(GenerateJsonSchema):
    @override
    def field_title_should_be_set(self, schema: object) -> bool:
        return False


def main() -> None:
    model_refs, schema = models_json_schema(
        [(model, "serialization") for model in RESPONSE_MODELS],
        schema_generator=TypeScriptSchemaGenerator,
    )
    definitions = schema["$defs"]
    for definition in definitions.values():
        if isinstance(definition.get("title"), str):
            definition["title"] = definition["title"].removeprefix("Api")

    schemas = {
        model.__name__.removeprefix("Api"): {
            **definitions[model_ref["$ref"].removeprefix("#/$defs/")],
            "$defs": definitions,
        }
        for (model, _), model_ref in model_refs.items()
    }
    print(json.dumps(schemas))


if __name__ == "__main__":
    main()
