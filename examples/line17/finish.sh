#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
pic=delivery/picture.mp4
check(){
 [[ -s "$1" ]] && [[ "$(ffprobe -v error -select_streams v -show_entries stream=nb_frames -of csv=p=0 "$1" 2>/dev/null)" = "$2" ]]
}
audio(){
 for i in $(seq 1 270); do
  if [[ -s audio/music.wav && -s audio/foley.wav ]] &&
       [[ "$(ffprobe -v error -show_entries format=duration -of csv=p=0 audio/music.wav 2>/dev/null)" = '35.000000' ]] &&
       [[ "$(ffprobe -v error -show_entries format=duration -of csv=p=0 audio/foley.wav 2>/dev/null)" = '35.000000' ]]; then
     break
  fi
  sleep 3
 done
 python3 mix.py > delivery/mix.log
}
audio & aid=$!
for i in $(seq 1 270); do
 if check three/A.mp4 345 && check motion/B.mp4 405 && check three/C.mp4 300; then break; fi
 sleep 3
done
python3 compose.py > delivery/picture.log
wait "$aid"
output=delivery/Line-17-TikTok.mp4
ffmpeg -v error -y -i "$pic" -i delivery/master.wav -map 0:v:0 -map 1:a -c:v copy -c:a aac -b:a 192k -movflags +faststart -shortest "$output"
if [ "$(stat -c %s "$output")" -gt 19500000 ]; then
 ffmpeg -v error -y -i "$pic" -i delivery/master.wav -map 0:v -map 1:a -c:v libx264 -preset fast -b:v 3900k -maxrate 4270k -bufsize 4270k -threads 2 -pix_fmt yuv420p -c:a aac -b:a 192k -movflags +faststart -shortest "$output"
fi
test "$(stat -c %s "$output")" -lt 20971520
ffmpeg -v error -xerror -threads 2 -i "$output" -f null -
ffprobe -v error -show_entries stream=codec_type,codec_name,width,height,r_frame_rate,nb_frames,channels:format=duration,size -of compact "$output"
ffmpeg -hide_banner -i "$output" -af ebur128=peak=true -vn -f null - 2>&1 | tail -n 16
