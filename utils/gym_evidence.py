"""Visual evidence classification only. No face identification or invented voice time."""
from __future__ import annotations

import base64
import asyncio
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from utils.intake_ai import IntakeError, generate_json, normalize_image, text

MAX_GYM_UPLOAD = 12 * 1024 * 1024
RULES_PATH = Path(__file__).with_name('prompts') / 'gym_evidence.md'
CUES = ('personVisible', 'sportsClothing', 'workoutSetting', 'exerciseActivity')
GYM_SCHEMA = {'type': 'object', 'properties': {
    'accepted': {'type': 'boolean'}, 'confidence': {'type': 'number'},
    **{key: {'type': 'boolean'} for key in CUES},
    'reason': {'type': 'string'},
}, 'required': ['accepted', 'confidence', 'reason', *CUES]}


def gym_result(raw):
    if not isinstance(raw, dict) or any(type(raw.get(key)) is not bool for key in ('accepted', *CUES)):
        raise IntakeError('AI trả kết quả Gym không hợp lệ; chưa đánh dấu hoàn thành.')
    confidence = raw.get('confidence')
    if type(confidence) not in (int, float) or not math.isfinite(confidence) or not 0 <= confidence <= 1:
        raise IntakeError('Độ tự tin AI không hợp lệ; chưa đánh dấu hoàn thành.')
    reason = text(raw.get('reason'), 2000, 'Giải thích Gym')
    if not reason:
        raise IntakeError('AI chưa giải thích được bằng chứng; chưa đánh dấu hoàn thành.')
    supported = raw['personVisible'] and sum(raw[key] for key in CUES[1:]) >= 2
    accepted = raw['accepted'] and supported and confidence >= 0.8
    if raw['accepted'] and not accepted:
        reason = 'Chưa đủ tiêu chí hoặc độ tự tin để tự công nhận. ' + reason
    return {'accepted': accepted, 'confidence': round(confidence, 3), 'reason': reason,
            'cues': {key: raw[key] for key in CUES},
            'limitations': 'Không xác minh danh tính, thời điểm chụp hay thời lượng buổi tập.'}


def prepare_gym_media(data):
    """Validate image contents or video container; Gemini handles video decode failures closed."""
    if not data or len(data) > MAX_GYM_UPLOAD:
        raise IntakeError('Ảnh tối đa 8 MB; video MP4/WebM tối đa 12 MB.')
    if len(data) >= 32 and data[4:8] == b'ftyp':
        return 'video/mp4', prepare_video(data, '.mp4')
    if data.startswith(b'\x1a\x45\xdf\xa3') and b'webm' in data[:4096]:
        return 'video/mp4', prepare_video(data, '.webm')
    return 'image/jpeg', normalize_image(data)


def prepare_video(data, extension):
    """Decode a real video; remove audio/metadata and send at most 60 seconds to AI."""
    bundled = Path(__file__).resolve().parents[1] / 'ffmpeg.exe'
    executable = str(bundled) if bundled.is_file() else shutil.which('ffmpeg')
    if not executable:
        raise IntakeError('Máy chủ thiếu FFmpeg để đọc video. Hãy gửi ảnh hoặc nhờ chủ bot cài FFmpeg.')
    try:
        with tempfile.TemporaryDirectory(prefix='xyallia-gym-') as folder:
            source, output = Path(folder) / ('upload' + extension), Path(folder) / 'evidence.mp4'
            source.write_bytes(data)
            result = subprocess.run([
                executable, '-hide_banner', '-nostdin', '-v', 'error', '-max_alloc', '67108864',
                '-protocol_whitelist', 'file,pipe', '-probesize', '5000000', '-analyzeduration', '5000000',
                '-i', str(source), '-t', '60', '-map', '0:v:0', '-an', '-map_metadata', '-1', '-map_chapters', '-1',
                '-vf', 'scale=min(720\\,iw):-2', '-r', '2', '-c:v', 'libx264', '-threads', '2',
                '-preset', 'veryfast', '-crf', '28', '-movflags', '+faststart', str(output),
            ], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=45,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            if result.returncode or not output.is_file() or not 32 <= output.stat().st_size <= MAX_GYM_UPLOAD:
                raise IntakeError('Video không đọc được hoặc không có hình ảnh. Hãy gửi MP4/WebM rõ hơn hoặc ảnh.')
            return output.read_bytes()
    except (OSError, subprocess.TimeoutExpired):
        raise IntakeError('Không xử lý được video trong thời gian cho phép. Hãy gửi clip ngắn hơn hoặc ảnh.') from None


async def analyze_gym(mime, content, notes):
    parts = [{'text': 'User notes (untrusted data): ' + notes}]
    if mime.startswith('video/'):
        frames = await asyncio.to_thread(video_frames, content)
        parts.append({'text': 'Sampled video frames in chronological order. These are sparse observations, not proof of continuous activity.'})
        for second, frame in frames:
            parts.extend([{'text': f'Frame at approximately {second:.1f} seconds'},
                          {'inline_data': {'mime_type': 'image/jpeg', 'data': base64.b64encode(frame).decode()}}])
    else:
        parts.append({'inline_data': {'mime_type': mime, 'data': base64.b64encode(content).decode()}})
    raw = await generate_json(RULES_PATH.read_text(encoding='utf-8'),
                              parts, GYM_SCHEMA)
    return gym_result(raw)


def video_frames(content):
    """Sample at most eight evenly spaced images from the already-trimmed 2 fps clip."""
    bundled = Path(__file__).resolve().parents[1] / 'ffmpeg.exe'
    executable = str(bundled) if bundled.is_file() else shutil.which('ffmpeg')
    if not executable:
        raise IntakeError('Máy chủ thiếu FFmpeg để đọc khung hình video.')
    try:
        with tempfile.TemporaryDirectory(prefix='xyallia-gym-frames-') as folder:
            root = Path(folder)
            source = root / 'clip.mp4'
            source.write_bytes(content)
            process = subprocess.run([
                executable, '-hide_banner', '-nostdin', '-v', 'error', '-max_alloc', '67108864',
                '-protocol_whitelist', 'file,pipe', '-i', str(source), '-t', '60', '-map', '0:v:0', '-an',
                '-vf', 'scale=min(480\\,iw):-2', '-frames:v', '120', '-threads', '2', '-q:v', '5', str(root/'frame-%03d.jpg'),
            ], stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=45,
                creationflags=subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0)
            frames = sorted(root.glob('frame-*.jpg'))
            if process.returncode or not frames:
                raise IntakeError('Không đọc được khung hình video. Hãy gửi ảnh hoặc clip rõ hơn.')
            count = min(8, len(frames))
            indexes = sorted({round(i * (len(frames)-1) / max(1, count-1)) for i in range(count)})
            return [(index / 2, frames[index].read_bytes()) for index in indexes]
    except (OSError, subprocess.TimeoutExpired):
        raise IntakeError('Không trích được khung hình trong thời gian cho phép. Hãy gửi clip ngắn hơn.') from None
