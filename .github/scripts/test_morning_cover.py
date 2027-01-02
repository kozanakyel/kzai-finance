import base64
import io
import unittest
from unittest.mock import patch

from PIL import Image
import morning_cover as art


class CoverTest(unittest.TestCase):
    @patch.object(art, "request")
    def test_failover(self, request):
        out = io.BytesIO()
        Image.new("RGB", (1024, 576)).save(out, "PNG")
        url = "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()
        request.side_effect = [TimeoutError(), art.json.dumps({
            "model": art.MODEL,
            "choices": [{"message": {"images": [{"image_url": {"url": url}}]}}],
        })]
        body = art.render("test", {"OPEN_ROUTER_API_KEY":"mock", "RESPAN_API_KEY":"mock"})
        self.assertEqual(base64.b64decode(body)[8:12], b"WEBP")
        self.assertEqual([call.args[2]["model"] for call in request.call_args_list], [art.MODEL]*2)

    @patch.object(art, "request", return_value=b"stored")
    def test_already_stored(self, request):
        art.publish("2027-01-01", {"CLOUDFLARE_ACCOUNT_ID":"mock","CLOUDFLARE_API_TOKEN":"mock"})
        request.assert_called_once()

    @patch.object(art, "request", return_value=b"{}")
    def test_missing_payload(self, request):
        with self.assertRaises(RuntimeError):
            art.render("test", {"OPEN_ROUTER_API_KEY":"mock","RESPAN_API_KEY":"mock"})
        self.assertEqual(request.call_count, 2)


if __name__ == "__main__":
    unittest.main()
