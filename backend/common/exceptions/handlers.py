import logging

from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("collabrix.exceptions")


def custom_exception_handler(exc, context):
    response = exception_handler(exc, context)

    if response is not None:
        return Response(
            {
                "success": False,
                "message": response.status_text,
                "errors": response.data,
            },
            status=response.status_code,
        )

    view = context.get("view") if isinstance(context, dict) else None
    logger.exception(
        "Unhandled API exception in %s",
        view.__class__.__name__ if view else "unknown_view",
        exc_info=exc,
    )

    return Response(
        {
            "success": False,
            "message": "Internal Server Error",
            "errors": None,
        },
        status=status.HTTP_500_INTERNAL_SERVER_ERROR,
    )
