import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from apps.files.models import File
from apps.workspaces.models import Workspace, WorkspaceMember, WorkspaceRole

User = get_user_model()


class FileManagementTests(TransactionTestCase):
    def setUp(self):
        self.media_dir = tempfile.mkdtemp(prefix="collabrix_files_test_")
        self.user = User.objects.create_user(
            username="file_alice", email="file_alice@example.com", password="pw"
        )
        self.outsider = User.objects.create_user(
            username="file_outsider", email="file_outsider@example.com", password="pw"
        )
        self.ws = Workspace.objects.create(
            owner=self.user, name="Files WS", slug="files-ws"
        )
        WorkspaceMember.objects.create(
            workspace=self.ws, user=self.user, role=WorkspaceRole.OWNER
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def tearDown(self):
        shutil.rmtree(self.media_dir, ignore_errors=True)

    def test_upload_deduplication_blocked_types_download_permissions_and_delete(self):
        with override_settings(MEDIA_ROOT=self.media_dir, TESTING=True):
            # Blocked extension rejected
            bad = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/octet-stream")
            bad_res = self.client.post(f"/api/v1/workspaces/{self.ws.id}/files/", {"file": bad})
            self.assertEqual(bad_res.status_code, 400)

            # Valid upload
            good1 = SimpleUploadedFile("report.txt", b"hello collabrix", content_type="text/plain")
            res1 = self.client.post(f"/api/v1/workspaces/{self.ws.id}/files/", {"file": good1})
            self.assertEqual(res1.status_code, 200)
            file_id = res1.data["id"]

            # Duplicate upload with same bytes returns existing file without creating duplicate
            good2 = SimpleUploadedFile("report_copy.txt", b"hello collabrix", content_type="text/plain")
            res2 = self.client.post(f"/api/v1/workspaces/{self.ws.id}/files/", {"file": good2})
            self.assertEqual(res2.status_code, 200)
            self.assertEqual(res2.data["id"], file_id)
            self.assertEqual(File.objects.filter(workspace=self.ws, is_deleted=False).count(), 1)

            # Authorized streaming download
            dl_ok = self.client.get(f"/api/v1/files/{file_id}/download/")
            self.assertEqual(dl_ok.status_code, 200)
            self.assertEqual(b"".join(dl_ok.streaming_content), b"hello collabrix")
            dl_ok.close()

            # Outsider cannot download
            self.client.force_authenticate(user=self.outsider)
            dl_forbidden = self.client.get(f"/api/v1/files/{file_id}/download/")
            self.assertEqual(dl_forbidden.status_code, 403, dl_forbidden.content)

            # Owner deletes file -> soft deleted and storage cleaned up
            self.client.force_authenticate(user=self.user)
            del_res = self.client.delete(f"/api/v1/files/{file_id}/")
            self.assertEqual(del_res.status_code, 200)
            self.assertEqual(File.objects.filter(workspace=self.ws, is_deleted=False).count(), 0)
