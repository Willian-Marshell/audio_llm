[English](README.md) | 简体中文

# 语音-LLM交互通路实现

本示例测试于RDK S100 & S100P平台，外设接线如下图所示。

![外设接线图|690x433](./img/connect.png)

## 1、设备确认与测试

参考来源：[3.2.1 RDK S100 系列音频使用指南 | RDK DOC](https://developer.d-robotics.cc/rdk_doc/rdk_s/Basic_Application/audio/audio_board_s100)

1. 确认设备编号

```bash
### 1、确认设备编号
arecord -l
aplay -l
# 检查硬件支持能力 1,0对应卡号和设备号
arecord --dump-hw-params -Dhw:1,0
aplay --dump-hw-params -Dhw:1,0 /dev/zero
```

1. 本地音频收放测试

```bash
### 2、录音
arecord -Dhw:1,0 -c 1 -r 16000 -f S16_LE -t wav -d 5 test.wav
# 音频转换
ffmpeg -i test.wav -ac 2 -ar 48000 test_c2.wav
# 音频播放
aplay -Dhw:1,0 test_c2.wav
```

## 2、算法包安装：

```bash
sudo apt update
# ROS2编译工具安装
sudo apt install python3-colcon-common-extensions
# 安装算法包
sudo apt install tros-humble-sensevoice-ros2\
 tros-humble-hobot-tts \
 tros-humble-hobot-xlm
```

## 3、单步测试

### 3.1 文本转语音（TTS）

参考来源：[5.2.8 文本转语音 | RDK DOC](https://developer.d-robotics.cc/rdk_doc/rdk_s/Robot_development/quick_demo/hobot_tts)

通过TTS模型实现文本转语音功能。

```bash
# 安装tts_model并解压到tros下
wget http://archive.d-robotics.cc/tts-model/tts_model.tar.gz
sudo tar -xf tts_model.tar.gz -C /opt/tros/${TROS_DISTRO}/lib/hobot_tts/
```

1. 启动TTS节点

```bash
source /opt/tros/humble/setup.bash
# 屏蔽调式打印信息
export GLOG_minloglevel=1
# 启动，配置对应的设备号
ros2 run hobot_tts hobot_tts --ros-args -p playback_device:="plughw:1,0"
```

2. 测试，手动发布话题进行测试，发布话题后音频设备应有声音输出。

```bash
ros2 topic pub --once /tts_text std_msgs/msg/String "{data: "" 你好，我是地瓜机器人小助手""}"
```

### 3.2 语音转文本（ASR）

参考来源：[Sensevoice | RDK DOC](https://developer.d-robotics.cc/rdk_doc/rdk_s/Robot_development/boxs/audio/sensevoice_ros2)

通过ASR的.gguf模型实现语音转文本功能。

模型路径：/opt/tros/humble/lib/sensevoice_ros2/model/

1. 启动ASR节点

```bash
source /opt/tros/humble/setup.bash
ros2 run sensevoice_ros2 sensevoice_ros2 --ros-args -p push_wakeup:=0 \
    -p asr_pub_topic_name:=/prompt_text \
    -p micphone_name:="plughw:1,0"
```
**※※※需要注意的是，文本话题的发布需要使用唤醒词“你好”来触发。※※※**

### 3.3 LLM（hbm量化格式）

参考来源：[DeepSeek大语言模型 | RDK DOC](https://developer.d-robotics.cc/rdk_doc/rdk_s/Robot_development/boxs/generate/hobot_xlm)

1. 下载LLM量化模型(.hbm格式)

在S100(P)系统中创建一个工作目录（如\~/Audio_LLM/），下载量化模型到本地，这里以官方支持的`DeepSeek_R1_Distill_Qwen_1.5B`作为示例。

```bash
mkdir Audio_LLM && cd Audio_LLM
wget -c ftp://oeftp@sdk.d-robotics.cc/oe_llm/model/DeepSeek_R1_Distill_Qwen_1.5B_1024.hbm --ftp-password=Oeftp~123$%
```

2. 添加配置文件，从tros中复制

```bash
# config中为示例使用的模型配置文件
cp -r /opt/tros/humble/lib/hobot_xlm/config/ .
```

1. 默认系统配置即可体验该功能。若模型参数量大，可以尝试修改系统配置来满足推理需求。

```bash
# 设置 ION 内存空间最大, 满足大模型推理需求
/usr/hobot/bin/hb_switch_ion.sh balanced # 更激进的话，使用bpu_first参数
reboot
# 设置性能模式（仅S100P）
devmem 0x2b047000 32 0x99
devmem 0x2b047004 32 0x99
```

4. 在当前工作目录下（存在模型文件和config配置），启动订阅发布方式节点：

```bash
source /opt/tros/humble/setup.bash
lib=/opt/tros/humble/lib/hobot_xlm/lib
export LD_LIBRARY_PATH=${lib}:${LD_LIBRARY_PATH}

# 启动
ros2 run hobot_xlm hobot_xlm --ros-args -p feed_type:=1 \
    -p ros_string_sub_topic_name:="/prompt_text" \
    -p model_name:="DeepSeek_R1_Distill_Qwen_1.5B"
```

5. 手动发布/prompt_text话题：

```bash
 ros2 topic pub --once /prompt_text std_msgs/msg/String "{data: ""Please make a self-introduction in Chinese""}"
```

## 4、语音交互

* **基本的语音交互流程**：

用户音频输入 —> ASR语音识别，发布提示词话题（如/prompt_text） —> LLM接收提示词话题，推理后发布语音文本话题（如/tts_text） —> TTS接收语音文本话题，输出音频。

### 4.1 基于hbm量化模型

以下流程主要用于LLM的hbm量化模型实现语音交互

1. 从仓库中克隆`audio_llm`功能包，导入到S100(P)系统中，在工作空间下编译即可。

编译后source：`source install/setup.bash`。

2. 编译完成后，即可在LLM的工作目录（包含模型和配置文件）下运行启动文件了。

```bash
cd /path/to/your/hbm_llm #该目录下需要有hbm模型文件、config配置目录
# 启动launch
ros2 launch audio_llm xlm.launch.py
```

语音交互测试效果如下：

![基于hbm量化LLM的语音交互效果](./img/talk_with_hbm_LLM.png)

### 4.2 基于gguf量化模型

除了使用hbm量化形式的LLM来进行语音交互外，还可以使用gguf量化形式的LLM，llama-cpp原生支持gguf格式LLM，因此可以使用tros的hobot-llamacpp算法包来进行推理。

1. 新建`Llama_LLM`工作目录、安装算法包及模型

```bash
sudo apt update
# 安装llamacpp及其依赖包
sudo apt install tros-humble-hobot-llamacpp tros-humble-hobot-shm

# 新建工作目录
mkdir Llama_LLM && cd Llama_LLM
# LLM模型、ViT模型下载
wget https://hf-mirror.com/D-Robotics/InternVL2_5-1B-GGUF-BPU/resolve/main/Qwen2.5-0.5B-Instruct-Q4_0.gguf
wget https://hf-mirror.com/D-Robotics/InternVL2_5-1B-GGUF-BPU/resolve/main/rdks100/vit_model_int16.hbm
# 从tros工作空间中复制配置文件
cp -r /opt/tros/humble/lib/hobot_llamacpp/config/ .
```

2. 模型测试

在`Llama_LLM`工作目录下，使用静态图片对ViT和LLM进行测试：

```bash
ros2 run hobot_llamacpp hobot_llamacpp --ros-args -p feed_type:=0 \
    -p image:=config/image2.jpg \
    -p image_type:=0 -p user_prompt:="描述一下这张图片." \
    -p model_file_name:=vit_model_int16.hbm \
    -p llm_model_name:=Qwen2.5-0.5B-Instruct-Q4_0.gguf
```

3. 语音交互

通过hobot_llamacpp中的launch文件进行启动，这里已将其中的两个launch文件复制到了功能包`audio_llm`中，直接执行即可。

```bash
# 复制启动文件
cd /path/to/rdk_ws/src/audio_llm/launch/
cp /opt/tros/humble/share/hobot_llamacpp/launch/llama_llm.launch.py .
cp /opt/tros/humble/share/hobot_llamacpp/launch/llama_vlm.launch.py .

# 编译
cd /path/to/your/rdk_ws
colcon build
```

编译完成后在`Llama_LLM`工作目录（包含模型和配置文件）下运行即可，效果如下。

```bash
# 启动llm对话，选择对应的音频设备
ros2 launch audio_llm llama_llm.launch.py audio_device:="plughw:1,0"
```

![基于gguf量化LLM的语音对话效果](./img/talk_with_gguf_LLM.png)

```bash
# 选择相机类型
export CAM_TYPE=usb #或者mipi
# 启动ViT+LLM图文对话，同时指定vit模型名称、选择对应的音频设备
ros2 launch audio_llm llama_vlm.launch.py \
    llamacpp_vit_model_file_name:=vit_model_int16.hbm \
    audio_device:="plughw:1,0"
```

![基于gguf量化LLM + hbm量化ViT模型的视觉-语音交互效果|599x500](./img/talk_with_gguf_VLM.png)

![USB相机的视觉捕获|679x500](./img/VLM_USB_Capture.png)
