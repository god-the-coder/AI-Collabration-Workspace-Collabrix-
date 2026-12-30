from rest_framework.views import APIView
from .services import ProfilePageService
from rest_framework.response import Response
from .serializers import (
    ProfileSerializer,
    TeammateProfileSerializer,
    ProfileAboutSerializer,
    ProfileContactSerializer,
    ProfileWorkspaceSerializer,
    ProfileProjectsSerializer,
)
from rest_framework.permissions import IsAuthenticated
from api.v1.activity.serializers import EventLogSerializer


def _serialize_profile_payload(result):
   profile_serializer_cls = (
       ProfileSerializer if result.get("is_self", True) else TeammateProfileSerializer
   )
   return {
       "is_self": result.get("is_self", True),
       "profile": profile_serializer_cls(result["profile"]).data,
       "summary": result["summary"],
       "about": ProfileAboutSerializer(result["about"]).data,
       "contact": ProfileContactSerializer(result["contact"]).data,
       "workspaces": ProfileWorkspaceSerializer(result["workspaces"], many=True).data,
       "active_projects": ProfileProjectsSerializer(result["active_projects"], many=True).data,
       "recent_activity": EventLogSerializer(result["recent_activity"], many=True).data,
   }


class ProfilePageAPIView(APIView):

   permission_classes = [IsAuthenticated]   
  
   def get(self, request):
      user = request.user
      result = ProfilePageService.get_profile_data(user)
      return Response(_serialize_profile_payload(result))


class UserProfilePageAPIView(APIView):

   permission_classes = [IsAuthenticated]

   def get(self, request, user_id):
      result = ProfilePageService.get_user_profile_data(request.user, user_id)
      return Response(_serialize_profile_payload(result))
    