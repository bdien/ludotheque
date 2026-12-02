"""Export selected Pydantic response schemas without importing the application."""

import json
from typing import override

from pydantic.json_schema import GenerateJsonSchema

from api.bigitems import BigItemResponse
from api.bigloans import BigLoanCreation, BigLoanResponse, BigLoanStartClose
from api.users import UserPreferences

# Add response models here as they are adopted by the WebUI.
RESPONSE_MODELS = (
    UserPreferences,
    BigItemResponse,
    BigLoanResponse,
    BigLoanCreation,
    BigLoanStartClose,
)


class TypeScriptSchemaGenerator(GenerateJsonSchema):
    @override
    def field_title_should_be_set(self, schema: object) -> bool:
        return False


def main() -> None:
    print(
        json.dumps(
            {
                model.__name__: model.model_json_schema(
                    mode="serialization", schema_generator=TypeScriptSchemaGenerator
                )
                for model in RESPONSE_MODELS
            }
        )
    )


if __name__ == "__main__":
    main()
