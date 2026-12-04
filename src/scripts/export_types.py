"""Export selected Pydantic response schemas without importing the application."""

import json
from typing import override

from pydantic.json_schema import GenerateJsonSchema

from api.bigitems import ApiBigItem, ApiBigItemResponse
from api.bigloans import BigLoanCreation, BigLoanResponse, BigLoanStartClose
from api.items import ApiItem, ApiItemCategory, ApiItemLink
from api.ledger import ApiLedgerEntry
from api.loans import ApiLoan
from api.users import ApiUserHistoryLoan, ApiUserMailResult, ApiUserPreferences

# Add response models here as they are adopted by the WebUI.
RESPONSE_MODELS = (
    ApiBigItemResponse,
    ApiBigItem,
    ApiItem,
    ApiItemCategory,
    ApiItemLink,
    ApiLedgerEntry,
    ApiLoan,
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

    # Build types
    alltypes = {
        model.__name__.removeprefix("Api"): model.model_json_schema(
            mode="serialization", schema_generator=TypeScriptSchemaGenerator
        )
        for model in RESPONSE_MODELS
    }
    # Remove prefix "Api" from model names
    for k, v in alltypes.items():
        v["title"] = v["title"].removeprefix("Api")
        alltypes[k] = v

    print(json.dumps(alltypes))


if __name__ == "__main__":
    main()
