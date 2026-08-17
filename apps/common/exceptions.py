import logging
from rest_framework.views import exception_handler
from rest_framework.response import Response
from rest_framework import status
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import ValidationError as DRFValidationError

logger = logging.getLogger("apps.common")


def custom_exception_handler(exc, context):
    """
    Standardized exception handler for REST Framework API responses.
    Returns:
    {
        "status": "error",
        "error_code": "VALIDATION_ERROR",
        "message": "Human readable error message",
        "details": {...}
    }
    """
    if isinstance(exc, DjangoValidationError):
        if hasattr(exc, "message_dict"):
            exc = DRFValidationError(detail=exc.message_dict)
        elif hasattr(exc, "messages"):
            exc = DRFValidationError(detail=exc.messages)
        else:
            exc = DRFValidationError(detail=str(exc))

    response = exception_handler(exc, context)

    if response is not None:
        custom_response_data = {
            "status": "error",
            "error_code": getattr(exc, "default_code", "API_ERROR").upper(),
            "message": "An error occurred processing your request.",
            "details": response.data,
        }

        if isinstance(response.data, dict) and "detail" in response.data:
            custom_response_data["message"] = str(response.data["detail"])
        elif isinstance(response.data, list):
            custom_response_data["message"] = "Validation errors occurred."

        response.data = custom_response_data
    else:
        logger.exception("Unhandled Exception: %s", str(exc), exc_info=exc)
        response = Response(
            {
                "status": "error",
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "An unexpected server error occurred.",
                "details": str(exc) if getattr(context.get("view"), "debug", False) else None,
            },
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    return response
