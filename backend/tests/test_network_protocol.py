import unittest

from app.network.protocol import FrameDecoder, encode_frame, validate_envelope


class NetworkProtocolTests(unittest.TestCase):
    def test_decoder_handles_partial_and_multiple_length_prefixed_frames(self):
        first = encode_frame({"version": 1, "type": "PING", "payload": {}})
        second = encode_frame({"version": 1, "type": "CHAT", "payload": {"message": "hi"}})
        decoder = FrameDecoder(max_frame_bytes=1024)

        self.assertEqual(decoder.feed(first[:3]), [])
        frames = decoder.feed(first[3:] + second)
        self.assertEqual([item["type"] for item in frames], ["PING", "CHAT"])

    def test_rejects_oversized_frames_and_invalid_envelopes(self):
        decoder = FrameDecoder(max_frame_bytes=4)
        with self.assertRaisesRegex(ValueError, "maximum"):
            decoder.feed((5).to_bytes(4, "big") + b"12345")
        with self.assertRaisesRegex(ValueError, "version"):
            validate_envelope({"type": "PING", "payload": {}})
        with self.assertRaisesRegex(ValueError, "type"):
            validate_envelope({"version": 1, "type": "bad type", "payload": {}})

