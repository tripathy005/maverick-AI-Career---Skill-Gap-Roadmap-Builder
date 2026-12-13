import base64
import json
from email import policy
from email.parser import BytesParser
from unittest.mock import Mock, patch
from urllib.parse import parse_qs

from django.core.mail import EmailMessage, EmailMultiAlternatives, get_connection, send_mail
from django.test import SimpleTestCase, override_settings

from .gmail import BACKEND_PATH, SEND_SCOPE, GmailDeliveryError

MAILBOX = "sender@example.com"
HTTPS = "common.gmail.http.client.HTTPSConnection"
TOKEN = {"access_token": "fake-access", "expires_in": 3600, "scope": SEND_SCOPE}


def response(status, data=None):
    return Mock(status=status, read=Mock(return_value=json.dumps(data).encode("utf-8")))


@override_settings(
    EMAIL_BACKEND=BACKEND_PATH,
    EMAIL_TIMEOUT=10,
    EMAIL_HOST_USER=MAILBOX,
    DEFAULT_FROM_EMAIL=f"Maverick <{MAILBOX}>",
    GMAIL_CLIENT_ID="fake-client",
    GMAIL_CLIENT_SECRET="fake-secret",
    GMAIL_REFRESH_TOKEN="fake-refresh",
)
class GmailTests(SimpleTestCase):
    def setUp(self):
        patcher = patch(HTTPS)
        self.https = patcher.start()
        self.addCleanup(patcher.stop)
        self.http = self.https.return_value

    def test_send_mail_refreshes_and_sends_plain_text(self):
        self.http.getresponse.side_effect = [response(200, TOKEN), response(200)]
        self.assertEqual(send_mail("Subject", "Plain text", None, ["to@example.com"]), 1)
        token, send = self.http.request.call_args_list
        self.assertEqual(token.args, ("POST", "/token"))
        self.assertEqual(parse_qs(token.kwargs["body"].decode("ascii")), {
            "grant_type": ["refresh_token"], "client_id": ["fake-client"],
            "client_secret": ["fake-secret"], "refresh_token": ["fake-refresh"],
        })
        self.assertEqual(send.args, ("POST", "/gmail/v1/users/me/messages/send"))
        self.assertEqual(send.kwargs["headers"]["Authorization"], "Bearer fake-access")
        self.assertEqual(
            [(call.args[0], call.kwargs["timeout"]) for call in self.https.call_args_list],
            [("oauth2.googleapis.com", 10), ("gmail.googleapis.com", 10)],
        )
        self.assertEqual(self.http.close.call_count, 2)
        mime = self.parse_message(send.kwargs["body"])
        self.assertEqual(mime["Subject"], "Subject")
        self.assertEqual(mime.get_content().strip(), "Plain text")

    @staticmethod
    def parse_message(body):
        return BytesParser(policy=policy.default).parsebytes(
            base64.urlsafe_b64decode(json.loads(body)["raw"])
        )

    def test_multipart_recipients_and_token_reuse_until_expiry(self):
        self.http.getresponse.side_effect = [
            response(200, TOKEN), response(200), response(200),
            response(200, {**TOKEN, "access_token": "fresh-access"}), response(200),
        ]
        connection = get_connection()
        message = EmailMultiAlternatives(
            "Multipart", "Text", to=["first@example.com", "second@example.com"],
            cc=["copy@example.com"], bcc=["blind@example.com"],
            headers={"To": "ignored@example.com"},
        )
        message.attach_alternative("<p>HTML</p>", "text/html")
        with patch("common.gmail.time.monotonic", side_effect=[100, 101, 3700]):
            self.assertEqual(connection.send_messages([message, message]), 2)
            self.assertEqual(connection.send_messages([message]), 1)
        requests = self.http.request.call_args_list
        self.assertEqual(len(requests), 5)
        self.assertEqual(requests[-1].kwargs["headers"]["Authorization"], "Bearer fresh-access")
        mime = self.parse_message(requests[1].kwargs["body"])
        self.assertEqual(str(mime["To"]), "first@example.com, second@example.com")
        self.assertEqual(str(mime["Cc"]), "copy@example.com")
        self.assertEqual(str(mime["Bcc"]), "blind@example.com")
        self.assertEqual(mime.get_body(("plain",)).get_content().strip(), "Text")
        self.assertEqual(mime.get_body(("html",)).get_content().strip(), "<p>HTML</p>")

    def test_invalid_configuration_or_headers_make_no_requests(self):
        for changes in (
            {"GMAIL_CLIENT_ID": ""}, {"GMAIL_CLIENT_SECRET": ""}, {"GMAIL_REFRESH_TOKEN": ""},
            {"EMAIL_HOST_USER": "invalid"}, {"DEFAULT_FROM_EMAIL": "other@example.com"},
            {"EMAIL_TIMEOUT": 0},
        ):
            with self.subTest(changes=tuple(changes)), override_settings(**changes):
                with self.assertRaises(GmailDeliveryError):
                    send_mail("subject", "text", None, ["to@example.com"])
        for message in (
            EmailMessage("test", "text", "different@example.com", ["to@example.com"]),
            EmailMessage("test\nX-Injected: value", "text", to=["to@example.com"]),
            EmailMessage("test", "text", bcc=["to@example.com\nX-Injected: value"]),
        ):
            with self.assertRaises(GmailDeliveryError):
                message.send()
        self.https.assert_not_called()

    def test_oauth_rejection_and_excess_scope_are_sanitized(self):
        for status, body, expected in (
            (400, {"error": "invalid_grant", "error_description": "private detail"}, "revoked"),
            (401, {"error": "private detail"}, "rejected"),
            (200, {**TOKEN, "scope": SEND_SCOPE + " private-scope"}, "invalid token or scope"),
        ):
            self.http.getresponse.return_value = response(status, body)
            with self.subTest(status=status), self.assertRaisesRegex(GmailDeliveryError, expected) as failure:
                send_mail("subject", "text", None, ["to@example.com"])
            self.assertNotIn("private", str(failure.exception))
        self.assertEqual(self.http.request.call_count, 3)

    def test_api_failures_do_not_replay_messages_and_silent_counts_successes(self):
        for status in (401, 403, 429, 503):
            with self.subTest(status=status):
                self.http.request.reset_mock()
                self.http.getresponse.side_effect = [response(200, TOKEN), response(status)]
                with self.assertRaises(GmailDeliveryError):
                    send_mail("subject", "text", None, ["to@example.com"])
                self.assertEqual(self.http.request.call_count, 2)
        self.http.getresponse.side_effect = [response(200, TOKEN), response(429), response(200)]
        message = EmailMessage("subject", "text", to=["to@example.com"])
        self.assertEqual(get_connection(fail_silently=True).send_messages([message, message]), 1)

    def test_timeout_is_sanitized_and_not_retried(self):
        self.http.getresponse.side_effect = [response(200, TOKEN), TimeoutError("private detail")]
        with self.assertRaisesRegex(GmailDeliveryError, "timed out") as failure:
            send_mail("subject", "text", None, ["to@example.com"])
        self.assertNotIn("private detail", str(failure.exception))
        self.assertEqual(self.http.request.call_count, 2)
        self.http.getresponse.side_effect = TimeoutError("private detail")
        self.assertEqual(send_mail("subject", "text", None, ["to@example.com"], fail_silently=True), 0)

    def test_no_recipients_skips_network(self):
        self.assertEqual(get_connection().send_messages([EmailMessage("test", "text")]), 0)
        self.https.assert_not_called()
