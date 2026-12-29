from django.urls import path

from api.v1.jobs.views import JobMetricsAPIView, JobRetryAPIView, JobStatusAPIView

urlpatterns = [
    path("metrics/", JobMetricsAPIView.as_view(), name="job-metrics"),
    path("<str:job_id>/", JobStatusAPIView.as_view(), name="job-status"),
    path("<str:job_id>/retry/", JobRetryAPIView.as_view(), name="job-retry"),
]
