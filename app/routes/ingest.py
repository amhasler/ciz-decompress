import os, tempfile, subprocess, json, uuid, shutil
from fastapi import APIRouter, BackgroundTasks
import boto3

router = APIRouter(prefix="/api")
S3_BUCKET = os.environ["S3_BUCKET"]
S3_REGION = os.environ.get("AWS_REGION", "us-east-1")
s3 = boto3.client("s3", region_name=S3_REGION)

def run_ffmpeg_extract(src_path: str, out_dir: str, fps_expr: str = "1"):
    cmd = ["ffmpeg", "-y", "-i", src_path, "-vf", f"fps={fps_expr}", os.path.join(out_dir, "frame%04d.png")]
    subprocess.run(cmd, check=True)

def upload_dir_to_s3(local_dir: str, s3_prefix: str):
    for fname in sorted(os.listdir(local_dir)):
        path = os.path.join(local_dir, fname)
        if os.path.isfile(path):
            s3.upload_file(path, S3_BUCKET, f"{s3_prefix}/{fname}")

def download_s3_to(local_path: str, key: str):
    s3.download_file(S3_BUCKET, key, local_path)

def write_metadata(project_id: str, upload_id: str, frames_prefix: str, n_frames: int):
    meta = {"project_id": project_id, "upload_id": upload_id, "frames_prefix": frames_prefix, "n_frames": n_frames, "sampler": "ffmpeg:fps=1"}
    s3.put_object(Bucket=S3_BUCKET, Key=f"projects/{project_id}/assets/{upload_id}/metadata.json", Body=json.dumps(meta).encode(), ContentType="application/json")

@router.post("/ingest-callback")
def ingest_callback(project_id: str, key: str, background_tasks: BackgroundTasks):
    upload_id = str(uuid.uuid4())
    def job():
        tmpdir = tempfile.mkdtemp()
        try:
            src = os.path.join(tmpdir, "video.bin")
            download_s3_to(src, key)
            frames_dir = os.path.join(tmpdir, "frames")
            os.makedirs(frames_dir, exist_ok=True)
            run_ffmpeg_extract(src, frames_dir, fps_expr="1")
            frames_prefix = f"projects/{project_id}/assets/{upload_id}/frames"
            upload_dir_to_s3(frames_dir, frames_prefix)
            n_frames = len([f for f in os.listdir(frames_dir) if f.lower().endswith(".png")])
            write_metadata(project_id, upload_id, frames_prefix, n_frames)
        finally:
            shutil.rmtree(tmpdir, ignore_errors=True)
    background_tasks.add_task(job)
    return {"ok": True, "message": "queued", "upload_id": upload_id}
