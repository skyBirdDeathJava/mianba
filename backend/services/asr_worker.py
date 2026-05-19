import sys
import os
import json
import tempfile
import shutil
import gc
import concurrent.futures
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def main():
    if len(sys.argv) < 2:
        print(json.dumps({"error": "No file path provided"}, ensure_ascii=False))
        sys.exit(1)

    file_path = sys.argv[1]
    context = sys.argv[2] if len(sys.argv) > 2 else ""
    num_threads = int(sys.argv[3]) if len(sys.argv) > 3 else 4

    try:
        from config import DASHSCOPE_API_KEY
        import dashscope
        from qwen3_asr_toolkit.qwen3asr import QwenASR
        from qwen3_asr_toolkit.audio_tools import load_audio, process_vad, save_audio_file, WAV_SAMPLE_RATE
        from silero_vad import load_silero_vad

        if not DASHSCOPE_API_KEY:
            print(json.dumps({"error": "DASHSCOPE_API_KEY not configured"}, ensure_ascii=False))
            sys.exit(1)

        dashscope.api_key = DASHSCOPE_API_KEY
        qwen3asr = QwenASR(model="qwen3-asr-flash")

        wav = load_audio(file_path)
        total_duration = len(wav) / WAV_SAMPLE_RATE
        print(f"[ASR-WORKER] duration={total_duration:.2f}s", file=sys.stderr)

        if total_duration >= 180:
            print(f"[ASR-WORKER] VAD segmenting...", file=sys.stderr)
            worker_vad_model = load_silero_vad(onnx=True)
            wav_list = process_vad(wav, worker_vad_model, segment_threshold_s=300)
            print(f"[ASR-WORKER] VAD done, segments: {len(wav_list)}", file=sys.stderr)
            del worker_vad_model
        else:
            wav_list = [(0, len(wav), wav)]

        del wav
        gc.collect()

        tmp_dir = tempfile.mkdtemp(prefix="qwen3_asr_")
        wav_name = os.path.basename(file_path)
        wav_path_list = []

        try:
            for idx, (_, _, wav_data) in enumerate(wav_list):
                wav_path = os.path.join(tmp_dir, f"{wav_name}_{idx}.wav")
                save_audio_file(wav_data, wav_path)
                wav_path_list.append(wav_path)

            del wav_list
            gc.collect()

            results = []
            languages = []
            with concurrent.futures.ThreadPoolExecutor(max_workers=num_threads) as executor:
                future_dict = {
                    executor.submit(qwen3asr.asr, wav_path, context): idx
                    for idx, wav_path in enumerate(wav_path_list)
                }
                for future in concurrent.futures.as_completed(future_dict):
                    idx = future_dict[future]
                    language, recog_text = future.result()
                    results.append((idx, recog_text))
                    languages.append(language)
                    completed_path = wav_path_list[idx]
                    if os.path.exists(completed_path):
                        os.remove(completed_path)

            results.sort(key=lambda x: x[0])
            full_text = " ".join(text for _, text in results)
            full_text = full_text.strip()
            detected_lang = Counter(languages).most_common(1)[0][0] if languages else "zh"
            print(f"[ASR-WORKER] done: text_len={len(full_text)}, lang={detected_lang}", file=sys.stderr)

            print(json.dumps({"full_text": full_text, "raw_text": ""}, ensure_ascii=False))
        finally:
            shutil.rmtree(tmp_dir, ignore_errors=True)
    except Exception as e:
        import traceback
        traceback.print_exc(file=sys.stderr)
        print(json.dumps({"error": str(e)}, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
