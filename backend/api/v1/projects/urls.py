from django.urls import path
from .views import ProjectsListRetrieveAPIView, CreateProjectAPIView, ProjectDetailAPIView, ProjectOverviewAPIView
from .views import ProjectTasksAPIView, ProjectMembersAPIView, ProjectMemberDetailAPIView, ProjectLogoUpdateAPIView, ProjectArchiveUpdateAPIView
from .views import AvailableProjectMembersAPIView, ProjectMilestonesAPIView, MilestoneDetailAPIView
from api.v1.activity.views import ProjectActivityAPIView

urlpatterns = [
    path(
        "list/",
        ProjectsListRetrieveAPIView.as_view()
    ),

    path(
        "create/",
        CreateProjectAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/",
        ProjectDetailAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/overview/",
        ProjectOverviewAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/tasks/", 
        ProjectTasksAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/members/",
        ProjectMembersAPIView.as_view()
    ),
    path(
        "<uuid:project_id>/members/<uuid:member_id>/",
        ProjectMemberDetailAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/members/available/",
        AvailableProjectMembersAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/logo/",
        ProjectLogoUpdateAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/archive/",
        ProjectArchiveUpdateAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/activity/",
        ProjectActivityAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/milestones/",
        ProjectMilestonesAPIView.as_view()
    ),

    path(
        "<uuid:project_id>/milestones/<uuid:milestone_id>/",
        MilestoneDetailAPIView.as_view()
    ),
]
