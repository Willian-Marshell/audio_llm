[简体中文](README_CN.md) | English

# Voice and Vision-Language Interaction on RDK S100 / S100P

`audio_llm` is a ROS 2 launch package that connects speech recognition, a local language model, and speech synthesis on D-Robotics RDK S100 and S100P. It also includes a camera-based vision-language mode for spoken questions about the scene.

The package assembles existing TROS nodes; it does not contain the ASR, LLM, vision encoder, or TTS model weights.

![RDK board and speaker used in the project](img/cover_voice.jpg)

- **HBM voice dialogue:** SenseVoice → `hobot_xlm` → `hobot_tts`.
- **GGUF voice dialogue:** SenseVoice → `hobot_llamacpp` → `hobot_tts`.
- **Vision-language dialogue:** camera images + spoken questions → HBM vision encoder + GGUF language model → speech output.

The local ASR/TTS paths are selected by default. The GGUF launch files also support optional cloud ASR/TTS nodes when explicitly configured.

[Original project article and demonstration video](https://forum.d-robotics.cc/t/topic/35171) · [Forum-hosted demonstration MP4](https://forum.d-robotics.cc/uploads/default/original/2X/d/df25bf2172dfc1475c3cb0181b3c981513b1654f.mp4)

The original article reports approximately **1.5 seconds from the end of a spoken instruction to the first spoken response** in its 1.5B LLM demonstration. This is the author's reported result for that setup, not a benchmark for every model or operating mode.

## Hardware and software

- RDK S100 or S100P running an RDK system with **TROS Humble** installed at `/opt/tros/humble`.
- A microphone and speaker exposed as ALSA devices.
- A supported USB or MIPI camera for vision-language interaction.
- Compatible model files and configuration files, prepared as described below.

![Hardware connections](img/connect.png)

The instructions below run **on the RDK board**, in Bash. Replace example audio devices, camera devices, and model paths with those for your setup.

## 1. Check the audio devices

```bash
arecord -l
aplay -l

# Example: card 1, device 0
arecord --dump-hw-params -Dhw:1,0
aplay --dump-hw-params -Dhw:1,0 /dev/zero
```

Test recording and playback before starting the models:

```bash
arecord -Dhw:1,0 -c 1 -r 16000 -f S16_LE -t wav -d 5 test.wav
ffmpeg -i test.wav -ac 2 -ar 48000 test_c2.wav
aplay -Dhw:1,0 test_c2.wav
```

Reference: [RDK S100 series audio guide](https://developer.d-robotics.cc/rdk_doc/rdk_s/Basic_Application/audio/audio_board_s100).

## 2. Install dependencies and build this package

```bash
sudo apt update
sudo apt install git ffmpeg python3-colcon-common-extensions \
  tros-humble-sensevoice-ros2 tros-humble-hobot-tts tros-humble-hobot-xlm

source /opt/tros/humble/setup.bash
mkdir -p ~/rdk_ws/src
cd ~/rdk_ws/src
git clone https://github.com/Willian-Marshell/audio_llm.git
cd ~/rdk_ws
colcon build --packages-select audio_llm
source install/setup.bash
```

For the GGUF modes, also install:

```bash
sudo apt install tros-humble-hobot-llamacpp tros-humble-hobot-shm
```

The vision launch additionally uses `hobot_codec`, `websocket`, and the selected camera/image publisher package (`hobot_usb_cam`, `mipi_cam`, or `hobot_image_publisher`). These must be available in your TROS installation. Check a package with `ros2 pkg prefix <package_name>`.

The launch files are already included in this repository; copying them from the system installation is unnecessary.

## 3. Prepare and test the individual components

### Text-to-speech (TTS)

Prepare the TTS model using the [TROS text-to-speech guide](https://developer.d-robotics.cc/rdk_doc/rdk_s/Robot_development/quick_demo/hobot_tts). The original example uses:

```bash
source /opt/tros/humble/setup.bash
wget http://archive.d-robotics.cc/tts-model/tts_model.tar.gz
sudo tar -xf tts_model.tar.gz -C /opt/tros/humble/lib/hobot_tts/
export GLOG_minloglevel=1
ros2 run hobot_tts hobot_tts --ros-args \
  -p playback_device:="plughw:1,0"
```

In another terminal, source TROS and publish a test message:

```bash
source /opt/tros/humble/setup.bash
ros2 topic pub --once /tts_text std_msgs/msg/String \
  "{data: '你好，我是地瓜机器人小助手'}"
```

### Speech recognition (ASR)

The original example uses the SenseVoice GGUF model under `/opt/tros/humble/lib/sensevoice_ros2/model/`. See the [SenseVoice guide](https://developer.d-robotics.cc/rdk_doc/rdk_s/Robot_development/boxs/audio/sensevoice_ros2).

```bash
source /opt/tros/humble/setup.bash
ros2 run sensevoice_ros2 sensevoice_ros2 --ros-args \
  -p push_wakeup:=0 \
  -p asr_pub_topic_name:=/prompt_text \
  -p micphone_name:="plughw:1,0"
```

In the documented setup, say **“你好” (nǐ hǎo)** to trigger publication of the recognized prompt. Confirm output with `ros2 topic echo /prompt_text`.

### HBM language model

Obtain the compatible **DeepSeek_R1_Distill_Qwen_1.5B** HBM model using the [official model guide](https://developer.d-robotics.cc/rdk_doc/rdk_s/Robot_development/boxs/generate/hobot_xlm) and the model source in the [Chinese README](README_CN.md). Model download locations and toolchain compatibility are maintained by D-Robotics.

Prepare a working directory containing the downloaded HBM and the supplied configuration:

```bash
mkdir -p ~/Audio_LLM
cd ~/Audio_LLM
# Place DeepSeek_R1_Distill_Qwen_1.5B_1024.hbm in this directory.
cp -r /opt/tros/humble/lib/hobot_xlm/config/ .

source /opt/tros/humble/setup.bash
export LD_LIBRARY_PATH="/opt/tros/humble/lib/hobot_xlm/lib:${LD_LIBRARY_PATH:-}"
ros2 run hobot_xlm hobot_xlm --ros-args \
  -p feed_type:=1 \
  -p ros_string_sub_topic_name:=/prompt_text \
  -p model_name:=DeepSeek_R1_Distill_Qwen_1.5B
```

In another terminal:

```bash
source /opt/tros/humble/setup.bash
ros2 topic pub --once /prompt_text std_msgs/msg/String \
  "{data: 'Please make a self-introduction in Chinese'}"
```

Memory requirements depend on the model. The original S100 example uses the `balanced` ION allocation profile; larger models on S100P may need a different allocation. Follow the board/model documentation before changing memory or performance settings.

Stop the standalone test nodes with `Ctrl+C` before launching the complete pipeline, so that they do not compete for audio devices or duplicate messages.

## 4. Run voice dialogue with an HBM model

```text
Microphone → SenseVoice → /prompt_text → hobot_xlm → /tts_text → TTS → Speaker
```

```bash
source /opt/tros/humble/setup.bash
source ~/rdk_ws/install/setup.bash
cd ~/Audio_LLM
ros2 launch audio_llm xlm.launch.py \
  micphone_name:="plughw:1,0" \
  playback_device:="plughw:1,0" \
  model_name:=DeepSeek_R1_Distill_Qwen_1.5B
```

The filename in this repository is **`xlm.launch.py`**. The launch file configures the `hobot_xlm` library path and starts ASR, LLM, and TTS together.

![HBM voice dialogue](img/talk_with_hbm_LLM.png)

## 5. Run GGUF voice or vision-language dialogue

### Prepare the models

```bash
source /opt/tros/humble/setup.bash
source ~/rdk_ws/install/setup.bash
mkdir -p ~/Llama_LLM
cd ~/Llama_LLM

wget https://hf-mirror.com/D-Robotics/InternVL2_5-1B-GGUF-BPU/resolve/main/Qwen2.5-0.5B-Instruct-Q4_0.gguf
wget https://hf-mirror.com/D-Robotics/InternVL2_5-1B-GGUF-BPU/resolve/main/rdks100/vit_model_int16.hbm
cp -r /opt/tros/humble/lib/hobot_llamacpp/config/ .
```

The GGUF language model is used by `hobot_llamacpp`; the HBM vision encoder is needed for image understanding. Do not describe the GGUF language model as a BPU-compiled HBM model.

Optional static-image check:

```bash
ros2 run hobot_llamacpp hobot_llamacpp --ros-args \
  -p feed_type:=0 \
  -p image:=config/image2.jpg \
  -p image_type:=0 \
  -p user_prompt:="描述一下这张图片。" \
  -p model_file_name:=vit_model_int16.hbm \
  -p llm_model_name:=Qwen2.5-0.5B-Instruct-Q4_0.gguf
```

### Voice-only conversation

```bash
source /opt/tros/humble/setup.bash
source ~/rdk_ws/install/setup.bash
cd ~/Llama_LLM
unset ASR_TYPE TTS_TYPE  # Select the local ASR/TTS paths.
ros2 launch audio_llm llama_llm.launch.py \
  audio_device:="plughw:1,0"
```

![GGUF voice dialogue](img/talk_with_gguf_LLM.png)

### Camera-based voice interaction

```bash
source /opt/tros/humble/setup.bash
source ~/rdk_ws/install/setup.bash
cd ~/Llama_LLM
unset ASR_TYPE TTS_TYPE
export CAM_TYPE=usb
ros2 launch audio_llm llama_vlm.launch.py \
  device:=/dev/video0 \
  llamacpp_vit_model_file_name:=vit_model_int16.hbm \
  audio_device:="plughw:1,0"
```

`CAM_TYPE` supports `usb`, `mipi`, and `fb` (a local image publisher). For MIPI, use a sensor supported by the board's camera driver and pass the matching `device` value. The default MIPI device in this launch file is `F37`.

Set the ViT filename explicitly for S100/S100P: the checked-in launch file's default is `vit_model_int16_v2.bin`, while this example downloads `vit_model_int16.hbm`.

![Vision-language voice dialogue](img/talk_with_gguf_VLM.png)

![USB camera view](img/VLM_USB_Capture.png)

## Repository layout

```text
audio_llm/
├── launch/
│   ├── xlm.launch.py        # HBM LLM + local ASR/TTS
│   ├── llama_llm.launch.py  # GGUF LLM + ASR/TTS
│   └── llama_vlm.launch.py  # Camera + HBM ViT + GGUF LLM + ASR/TTS
├── audio_llm/              # Python package
├── resource/               # ROS package index marker
├── img/                    # Hardware and result images
├── package.xml
├── setup.py
├── README.md               # English guide
└── README_CN.md            # Chinese guide
```

## Troubleshooting

| Symptom | Check |
|---|---|
| `audio_llm` or a launch file is not found | Build the workspace, source `~/rdk_ws/install/setup.bash`, and use one of the three filenames listed above. |
| No microphone input or no sound | Run the ALSA recording/playback tests first; verify the card/device numbers and stop any other process using the device. |
| ASR runs but the model does not receive a prompt | Include the documented wake phrase “你好” and inspect `/prompt_text`. |
| HBM model/configuration cannot be loaded | Run from the directory containing the compatible model and `config/`; confirm the model name and runtime version. |
| GGUF vision mode cannot load the vision encoder | Pass `llamacpp_vit_model_file_name:=vit_model_int16.hbm` and use the S100-compatible encoder. |
| Camera or codec package cannot be found | Check the TROS packages required by the selected `CAM_TYPE`, then verify the camera independently. |
| Unexpected cloud node dependency | Unset `ASR_TYPE` and `TTS_TYPE` to use the local defaults. |

This English guide has been checked against the repository's launch files. The hardware results are those reported in the original project; documentation updates do not constitute a new board-level test.
