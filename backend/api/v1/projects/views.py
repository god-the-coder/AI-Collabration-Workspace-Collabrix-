from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from .services import ProjectsListService, NewProjectService, ProjectDetailService, ProjectOverviewService, ProjectTasksService
from .serializers import ProjectOverviewSerializer,ProjectDetailSerializer,ProjectListSerializer, CreateProjectSerializer, CreateProjectResponseSerializer
from .serializers import ProjectLogoUpdateSerializer, ProjectArchiveUpdateSerializer
from rest_framework.response import Response
from .serializers import (
    ProjectMembersResponseSerializer,
    AvailableProjectMemberSerializer,
    AddProjectMembersSerializer,
    MilestoneSerializer,
    MilestoneCreateSerializer,
    MilestoneUpdateSerializer,
)
from .services import ProjectMembersService, MilestoneService


class ProjectsListRetrieveAPIView(APIView):
    

    def get(self, request):
     try: 
        result = ProjectsListService.get_projects_data(request.user)

        serializer = ProjectListSerializer(
            result["projects"],
            many=True
        )

        return Response({
            "summary": result["summary"],
            "projects": serializer.data
        })
     except Exception as e:
        print(type(e))
        print(e)
        raise


class CreateProjectAPIView(APIView):
   
   def post(self, request):
     try:
      serializer = CreateProjectSerializer(data=request.data)
      serializer.is_valid(raise_exception=True)

      resp = NewProjectService.create_project(
         user=request.user,
         validated_data=serializer.validated_data 
        )
      
      return Response(
         CreateProjectResponseSerializer(resp).data
      )
     except Exception as e:
       print(type(e))
       print(e)
       raise


class ProjectDetailAPIView(APIView):
    def get(self, request, project_id):
     try:
        project = ProjectDetailService.get_project(
            project_id,
            request.user
        )

        return Response(
            ProjectDetailSerializer(project).data
        )
     except Exception as e:
      print(type(e))
      print(e)
      raise


class ProjectLogoUpdateAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request, project_id):
        try:

            serializer = ProjectLogoUpdateSerializer(
                data=request.data
            )
            serializer.is_valid(raise_exception=True)

            ProjectDetailService.update_logo(
                user=request.user,
                project_id=project_id,
                logo_file=serializer.validated_data["logo"]
            )

            project = ProjectDetailService.get_project(
                project_id,
                request.user
            )

            return Response(
                ProjectDetailSerializer(project).data
            )
        except Exception as e:
            print(type(e))
            print(e)
            raise


class ProjectArchiveUpdateAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request, project_id):
        try:

            serializer = ProjectArchiveUpdateSerializer(
                data=request.data
            )
            serializer.is_valid(raise_exception=True)

            ProjectDetailService.set_archived(
                user=request.user,
                project_id=project_id,
                is_archived=serializer.validated_data["is_archived"]
            )

            project = ProjectDetailService.get_project(
                project_id,
                request.user
            )

            return Response(
                ProjectDetailSerializer(project).data
            )
        except Exception as e:
            print(type(e))
            print(e)
            raise


class ProjectOverviewAPIView(APIView):

    def get(self, request, project_id):

        project = ProjectOverviewService.get_overview(
            request.user,
            project_id
        )

        return Response(
            ProjectOverviewSerializer(project).data
        )
    

class ProjectTasksAPIView(APIView):

    def get(self, request, project_id):
      try:

        response = ProjectTasksService.get_project_tasks(
            request.user,
            project_id
        )

        return Response(response)
      except Exception as e:
         print(type(e))
         print(e)
         raise


class ProjectMembersAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):

        response = ProjectMembersService.get_members(
            request.user,
            project_id
        )

        return Response(
            ProjectMembersResponseSerializer(response).data
        )

    def post(self, request, project_id):
        try:

            serializer = AddProjectMembersSerializer(
                data=request.data
            )
            serializer.is_valid(raise_exception=True)

            members = ProjectMembersService.add_members(
                user=request.user,
                project_id=project_id,
                members_data=serializer.validated_data["members"]
            )

            return Response(
                ProjectMembersResponseSerializer(
                    {"members": members}
                ).data
            )
        except Exception as e:
            print(type(e))
            print(e)
            raise


class ProjectMemberDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def delete(self, request, project_id, member_id):
        ProjectMembersService.remove_member(
            user=request.user,
            project_id=project_id,
            member_id=member_id,
        )
        return Response(status=status.HTTP_204_NO_CONTENT)


class AvailableProjectMembersAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):
        try:

            available_members = ProjectMembersService.get_available_members(
                request.user,
                project_id
            )

            return Response({
                "available_members": AvailableProjectMemberSerializer(
                    available_members,
                    many=True
                ).data
            })
        except Exception as e:
            print(type(e))
            print(e)
            raise


class ProjectMilestonesAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def get(self, request, project_id):

        milestones = MilestoneService.get_milestones(
            request.user,
            project_id
        )

        return Response(
            MilestoneSerializer(milestones, many=True).data
        )

    def post(self, request, project_id):

        serializer = MilestoneCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        milestone = MilestoneService.create_milestone(
            user=request.user,
            project_id=project_id,
            validated_data=serializer.validated_data,
        )

        return Response(
            MilestoneSerializer(milestone).data,
            status=status.HTTP_201_CREATED,
        )


class MilestoneDetailAPIView(APIView):

    permission_classes = [IsAuthenticated]

    def patch(self, request, project_id, milestone_id):

        serializer = MilestoneUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)

        milestone = MilestoneService.update_milestone(
            user=request.user,
            project_id=project_id,
            milestone_id=milestone_id,
            validated_data=serializer.validated_data,
        )

        return Response(
            MilestoneSerializer(milestone).data
        )

    def delete(self, request, project_id, milestone_id):

        MilestoneService.delete_milestone(
            user=request.user,
            project_id=project_id,
            milestone_id=milestone_id,
        )

        return Response(status=status.HTTP_204_NO_CONTENT)

