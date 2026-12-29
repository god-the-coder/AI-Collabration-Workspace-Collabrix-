from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from api.v1.search.services import GlobalSearchService


class GlobalSearchAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = request.query_params.get("q", "")
        entity_type = request.query_params.get("type", "all")
        workspace_id = request.query_params.get("workspace_id")
        limit = request.query_params.get("limit", 8)

        data = GlobalSearchService.search(
            user=request.user,
            query=query,
            entity_type=entity_type,
            workspace_id=workspace_id,
            limit=limit,
        )
        return Response(data, status=status.HTTP_200_OK)
