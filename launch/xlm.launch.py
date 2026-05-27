import os
from launch import LaunchDescription
from launch_ros.actions import Node
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    
    push_wakeup = LaunchConfiguration('push_wakeup', default='0')
    asr_pub_topic_name = LaunchConfiguration('asr_pub_topic_name', default='/prompt_text')
    micphone_name = LaunchConfiguration('micphone_name', default='plughw:1,0')
    playback_device = LaunchConfiguration('playback_device', default='plughw:1,0')
    feed_type = LaunchConfiguration('feed_type', default='1')
    ros_string_sub_topic_name = LaunchConfiguration('ros_string_sub_topic_name', default='/prompt_text')
    model_name = LaunchConfiguration('model_name', default='DeepSeek_R1_Distill_Qwen_1.5B')

    # 为 hobot_xlm 节点设置 LD_LIBRARY_PATH
    # 注意：原始命令中的路径是 /opt/tros/humble/lib/hobot_xlm/lib
    xlm_lib_path = '/opt/tros/humble/lib/hobot_xlm/lib'
    current_ld_path = os.environ.get('LD_LIBRARY_PATH', '')
    if current_ld_path:
        new_ld_path = f"{xlm_lib_path}:{current_ld_path}"
    else:
        new_ld_path = xlm_lib_path
    
    # 添加 ROS_LOG_DIR 环境变量
    ros_log_dir = '/tmp/ros_logs'   # 或者任何现有可写目录，如 '/root/.ros/log'
    os.makedirs(ros_log_dir, exist_ok=True)
    
    hobot_xlm_env = {
        'LD_LIBRARY_PATH': new_ld_path,
        'ROS_LOG_DIR': ros_log_dir
    }

    return LaunchDescription([
        # 声明 launch 参数，允许外部修改
        DeclareLaunchArgument('push_wakeup', default_value='0',
                              description='Whether to push wakeup (0 or 1)'),
        DeclareLaunchArgument('asr_pub_topic_name', default_value='/prompt_text',
                              description='Topic name for ASR output'),
        DeclareLaunchArgument('micphone_name', default_value='plughw:1,0',
                              description='Micphone device name (ALSA)'),
        DeclareLaunchArgument('playback_device', default_value='plughw:1,0',
                              description='Playback device for TTS'),
        DeclareLaunchArgument('feed_type', default_value='1',
                              description='Feed type for hobot_xlm'),
        DeclareLaunchArgument('ros_string_sub_topic_name', default_value='/prompt_text',
                              description='Input topic for hobot_xlm (ASR result)'),
        DeclareLaunchArgument('model_name', default_value='DeepSeek_R1_Distill_Qwen_1.5B',
                              description='Model name for LLM'),

        # 1. sensevoice_ros2 节点
        Node(
            package='sensevoice_ros2',
            executable='sensevoice_ros2',
            name='sensevoice_ros2',
            output='screen',
            parameters=[{
                'push_wakeup': push_wakeup,
                'asr_pub_topic_name': asr_pub_topic_name,
                'micphone_name': micphone_name,
            }]
        ),

        # 2. hobot_tts 节点
        Node(
            package='hobot_tts',
            executable='hobot_tts',
            name='hobot_tts',
            output='screen',
            parameters=[{
                'playback_device': playback_device,
            }]
        ),

        # 3. hobot_xlm 节点（需要额外环境变量）
        Node(
            package='hobot_xlm',
            executable='hobot_xlm',
            name='hobot_xlm',
            output='screen',
            parameters=[{
                'feed_type': feed_type,
                'ros_string_sub_topic_name': ros_string_sub_topic_name,
                'model_name': model_name,
            }],
            env=hobot_xlm_env,
        ),
    ])