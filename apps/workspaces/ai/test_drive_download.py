from unittest.mock import patch

from django.test import SimpleTestCase

from .drive_download import (
    download_drive_text,
    DriveUnsupportedContent,
)

from .drive_api import DriveAPIError


class DriveDownloadTests(SimpleTestCase):

    def setUp(self):
        self.metadata = {
            "id": "test-document-123",
            "name": "Test document",
            "mimeType": "application/vnd.google-apps.document",
            "capabilities": {
                "canDownload": True,
            },
        }

    @patch("apps.workspaces.ai.drive_download._download_bytes")
    @patch("apps.workspaces.ai.drive_download.get_access_token")
    def test_google_doc_export(self, token_mock, download_mock):
        token_mock.return_value = "fake-test-token"
        download_mock.return_value = b"Sample company policy."

        result = download_drive_text(
            None,
            self.metadata,
        )

        self.assertEqual(
            result,
            "Sample company policy.",
        )

        download_mock.assert_called_once_with(
            "fake-test-token",
            "/files/test-document-123/export",
            {"mimeType": "text/plain"},
        )

    def test_unsupported_file(self):
        self.metadata["mimeType"] = "image/png"

        with self.assertRaises(DriveUnsupportedContent):
            download_drive_text(None, self.metadata)

    def test_download_permission_denied(self):
        self.metadata["capabilities"]["canDownload"] = False

        with self.assertRaises(DriveAPIError):
            download_drive_text(None, self.metadata)

    def test_oversized_file(self):
        self.metadata["mimeType"] = "text/plain"
        self.metadata["size"] = str(600 * 1024)

        with self.assertRaises(DriveUnsupportedContent):
            download_drive_text(None, self.metadata)