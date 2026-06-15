import sys
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal, QUrl, Qt
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtMultimediaWidgets import QVideoWidget
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QCheckBox,
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from src.converter import convert_mp4_to_gif
from src.optimizer import auto_optimize_to_target_size
from src.utils import (
    build_default_output_path,
    format_file_size,
    get_file_size_bytes,
    get_video_duration_seconds,
    hms_to_seconds,
    normalize_gif_path,
    seconds_to_hms,
    size_to_bytes,
)


class NumberStepper(QWidget):
    value_changed = Signal(object)

    def __init__(
        self,
        value=0,
        minimum=0,
        maximum=9999,
        step=1,
        suffix="",
        decimals=0,
        input_width=92,
    ):
        super().__init__()

        self.minimum = minimum
        self.maximum = maximum
        self.step = step
        self.suffix = suffix
        self.decimals = decimals
        self._value = value

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.down_button = QPushButton("−")
        self.down_button.setObjectName("MiniButton")
        self.down_button.setFixedSize(38, 38)

        self.value_input = QLineEdit()
        self.value_input.setObjectName("StepperInput")
        self.value_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.value_input.setFixedWidth(input_width)

        self.up_button = QPushButton("+")
        self.up_button.setObjectName("MiniButton")
        self.up_button.setFixedSize(38, 38)

        layout.addWidget(self.down_button)
        layout.addWidget(self.value_input)
        layout.addWidget(self.up_button)
        layout.addStretch()

        self.down_button.clicked.connect(self.decrease)
        self.up_button.clicked.connect(self.increase)
        self.value_input.editingFinished.connect(self.commit_text)

        self.set_value(value, emit_signal=False)

    def format_value(self, value):
        if self.decimals == 0:
            text = str(int(value))
        else:
            text = f"{float(value):.{self.decimals}f}"

        return f"{text}{self.suffix}"

    def parse_value(self, text):
        text = text.replace(self.suffix, "").strip()

        if self.decimals == 0:
            return int(float(text))

        return float(text)

    def set_value(self, value, emit_signal=True):
        value = max(self.minimum, min(self.maximum, value))
        self._value = value
        self.value_input.setText(self.format_value(value))

        if emit_signal:
            self.value_changed.emit(self.value())

    def value(self):
        if self.decimals == 0:
            return int(self._value)

        return float(self._value)

    def increase(self):
        self.set_value(self._value + self.step)

    def decrease(self):
        self.set_value(self._value - self.step)

    def commit_text(self):
        try:
            self.set_value(self.parse_value(self.value_input.text()))
        except ValueError:
            self.set_value(self._value, emit_signal=False)


class TimeStepper(QWidget):
    value_changed = Signal(str)

    def __init__(self, default_seconds=0, maximum_seconds=None):
        super().__init__()

        self._seconds = default_seconds
        self.maximum_seconds = maximum_seconds

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.down_button = QPushButton("−")
        self.down_button.setObjectName("MiniButton")
        self.down_button.setFixedSize(38, 38)

        self.time_input = QLineEdit()
        self.time_input.setObjectName("StepperInput")
        self.time_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time_input.setFixedWidth(126)

        self.up_button = QPushButton("+")
        self.up_button.setObjectName("MiniButton")
        self.up_button.setFixedSize(38, 38)

        layout.addWidget(self.down_button)
        layout.addWidget(self.time_input)
        layout.addWidget(self.up_button)
        layout.addStretch()

        self.down_button.clicked.connect(self.decrease)
        self.up_button.clicked.connect(self.increase)
        self.time_input.editingFinished.connect(self.commit_text)

        self.set_seconds(default_seconds, emit_signal=False)

    def set_maximum_seconds(self, maximum_seconds: int | None):
        self.maximum_seconds = maximum_seconds

        if maximum_seconds is not None and self._seconds > maximum_seconds:
            self.set_seconds(maximum_seconds)

    def set_seconds(self, seconds, emit_signal=True):
        seconds = max(0, int(seconds))

        if self.maximum_seconds is not None:
            seconds = min(seconds, self.maximum_seconds)

        self._seconds = seconds
        self.time_input.setText(seconds_to_hms(self._seconds))

        if emit_signal:
            self.value_changed.emit(self.text())

    def seconds(self):
        return self._seconds

    def text(self):
        return seconds_to_hms(self._seconds)

    def increase(self):
        self.set_seconds(self._seconds + 1)

    def decrease(self):
        self.set_seconds(self._seconds - 1)

    def commit_text(self):
        try:
            self.set_seconds(hms_to_seconds(self.time_input.text()))
        except ValueError:
            self.set_seconds(self._seconds, emit_signal=False)

    def set_time_enabled(self, enabled: bool):
        self.down_button.setEnabled(enabled)
        self.up_button.setEnabled(enabled)
        self.time_input.setReadOnly(not enabled)
        self.time_input.setEnabled(enabled)


class ConvertWorker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(int, str)

    def __init__(
        self,
        input_path: Path,
        output_path: Path,
        fps: int,
        scale_percent: int,
        quality: str,
        start_time: str,
        end_time: str,
        auto_fit: bool,
        target_bytes: int | None,
    ):
        super().__init__()

        self.input_path = input_path
        self.output_path = output_path
        self.fps = fps
        self.scale_percent = scale_percent
        self.quality = quality
        self.start_time = start_time
        self.end_time = end_time
        self.auto_fit = auto_fit
        self.target_bytes = target_bytes

    def run(self):
        try:
            if self.auto_fit:
                if self.target_bytes is None:
                    raise ValueError("Target size is required when Auto Fit is enabled.")

                result = auto_optimize_to_target_size(
                    input_path=self.input_path,
                    output_path=self.output_path,
                    target_bytes=self.target_bytes,
                    start_time=self.start_time,
                    end_time=self.end_time,
                    current_fps=self.fps,
                    current_scale_percent=self.scale_percent,
                    current_quality=self.quality,
                    progress_callback=lambda percent, text: self.progress.emit(percent, text),
                )

                self.finished.emit(result)
                return

            self.progress.emit(20, "Generating GIF...")

            result_path = convert_mp4_to_gif(
                input_path=self.input_path,
                output_path=self.output_path,
                fps=self.fps,
                scale_percent=self.scale_percent,
                quality=self.quality,
                start_time=self.start_time,
                end_time=self.end_time,
            )

            size_bytes = get_file_size_bytes(result_path)

            self.progress.emit(100, "Done.")

            self.finished.emit(
                {
                    "path": result_path,
                    "size_bytes": size_bytes,
                    "target_bytes": None,
                    "matched": True,
                    "preset": {
                        "fps": self.fps,
                        "scale_percent": self.scale_percent,
                        "quality": self.quality,
                    },
                }
            )

        except Exception as exc:
            self.failed.emit(str(exc))


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.input_path: Path | None = None
        self.worker_thread: QThread | None = None
        self.worker: ConvertWorker | None = None

        self.video_duration_seconds: int | None = None
        self.player_duration_ms: int = 0
        self.waiting_for_qt_duration = False
        self.is_converting = False
        self.is_slider_dragging = False

        self.setWindowTitle("MP4 to GIF Studio")
        self.resize(1280, 760)
        self.setMinimumSize(1080, 660)

        self.setup_media_player()
        self.setup_ui()
        self.apply_styles()

        self.set_time_controls_enabled(False)
        self.set_preview_controls_enabled(False)
        self.update_convert_button_state()

    def setup_media_player(self):
        self.media_player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)

        self.audio_output.setMuted(True)
        self.media_player.setAudioOutput(self.audio_output)

        self.media_player.durationChanged.connect(self.on_qt_duration_changed)
        self.media_player.positionChanged.connect(self.on_player_position_changed)
        self.media_player.playbackStateChanged.connect(self.on_playback_state_changed)

    def setup_ui(self):
        root = QWidget()
        root.setObjectName("Root")

        main_layout = QHBoxLayout(root)
        main_layout.setContentsMargins(24, 22, 24, 22)
        main_layout.setSpacing(20)

        left_scroll = QScrollArea()
        left_scroll.setObjectName("ToolScroll")
        left_scroll.setWidgetResizable(True)
        left_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        left_scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        left_scroll.setMinimumWidth(430)
        left_scroll.setMaximumWidth(540)

        left_content = QWidget()
        left_content.setObjectName("ToolPanel")
        left_content.setMinimumWidth(520)

        left_layout = QVBoxLayout(left_content)
        left_layout.setContentsMargins(0, 0, 10, 0)
        left_layout.setSpacing(16)

        left_layout.addWidget(self.create_header())
        left_layout.addWidget(self.create_io_card())
        left_layout.addWidget(self.create_gif_settings_card())
        left_layout.addWidget(self.create_time_range_card())
        left_layout.addWidget(self.create_action_card())
        left_layout.addStretch()

        left_scroll.setWidget(left_content)

        preview_card = self.create_preview_card()

        main_layout.addWidget(left_scroll, 4)
        main_layout.addWidget(preview_card, 6)

        self.setCentralWidget(root)

    def create_header(self):
        wrapper = QFrame()
        wrapper.setObjectName("Header")

        layout = QVBoxLayout(wrapper)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        title = QLabel("MP4 to GIF Studio")
        title.setObjectName("Title")

        subtitle = QLabel("Preview · Time range · FPS · Scale · Target-size auto fit")
        subtitle.setObjectName("Subtitle")

        layout.addWidget(title)
        layout.addWidget(subtitle)

        return wrapper

    def create_card(self, title_text):
        card = QFrame()
        card.setObjectName("Card")

        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 18, 20, 18)
        layout.setSpacing(14)

        title = QLabel(title_text)
        title.setObjectName("CardTitle")

        layout.addWidget(title)

        return card

    def create_io_card(self):
        card = self.create_card("Input / Output")

        layout = QGridLayout()
        layout.setHorizontalSpacing(10)
        layout.setVerticalSpacing(12)

        self.input_path_input = QLineEdit()
        self.input_path_input.setReadOnly(True)
        self.input_path_input.setPlaceholderText("Choose source video")

        input_button = QPushButton("Browse")
        input_button.clicked.connect(self.select_input_file)

        self.output_path_input = QLineEdit()
        self.output_path_input.setPlaceholderText("Choose output path and filename")

        output_button = QPushButton("Save As")
        output_button.clicked.connect(self.select_output_file)

        layout.addWidget(QLabel("Input"), 0, 0)
        layout.addWidget(self.input_path_input, 0, 1)
        layout.addWidget(input_button, 0, 2)

        layout.addWidget(QLabel("Output"), 1, 0)
        layout.addWidget(self.output_path_input, 1, 1)
        layout.addWidget(output_button, 1, 2)

        layout.setColumnStretch(1, 1)

        card.layout().addLayout(layout)

        return card

    def create_gif_settings_card(self):
        card = self.create_card("GIF Settings")

        layout = QGridLayout()
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(14)

        self.fps_stepper = NumberStepper(
            value=12,
            minimum=1,
            maximum=60,
            step=1,
            input_width=82,
        )

        self.scale_stepper = NumberStepper(
            value=100,
            minimum=10,
            maximum=200,
            step=5,
            suffix=" %",
            input_width=82,
        )

        self.quality_box = QComboBox()
        self.quality_box.addItems(["High", "Medium", "Low"])
        self.quality_box.setCurrentText("Medium")

        self.auto_fit_check = QCheckBox("Auto Fit Target Size")
        self.auto_fit_check.toggled.connect(self.on_auto_fit_toggled)

        self.target_size_stepper = NumberStepper(
            value=10.00,
            minimum=0.01,
            maximum=9999,
            step=1,
            decimals=2,
            input_width=88,
        )
        self.target_size_stepper.value_changed.connect(self.apply_auto_config_if_enabled)

        self.target_unit_box = QComboBox()
        self.target_unit_box.addItems(["MB", "KB"])
        self.target_unit_box.setCurrentText("MB")
        self.target_unit_box.setFixedWidth(88)
        self.target_unit_box.currentTextChanged.connect(self.apply_auto_config_if_enabled)

        target_row = QHBoxLayout()
        target_row.setSpacing(8)
        target_row.addWidget(self.target_size_stepper)
        target_row.addWidget(self.target_unit_box)
        target_row.addStretch()

        self.auto_config_hint = QLabel("Manual: 12 FPS · 100% scale · Medium")
        self.auto_config_hint.setObjectName("Hint")

        layout.addWidget(QLabel("FPS"), 0, 0)
        layout.addWidget(self.fps_stepper, 0, 1)

        layout.addWidget(QLabel("Scale"), 1, 0)
        layout.addWidget(self.scale_stepper, 1, 1)

        layout.addWidget(QLabel("Quality"), 2, 0)
        layout.addWidget(self.quality_box, 2, 1)

        layout.addWidget(self.auto_fit_check, 3, 0, 1, 2)

        layout.addWidget(QLabel("Target"), 4, 0)
        layout.addLayout(target_row, 4, 1)

        layout.addWidget(self.auto_config_hint, 5, 0, 1, 2)

        layout.setColumnStretch(1, 1)

        card.layout().addLayout(layout)

        return card

    def create_time_range_card(self):
        card = self.create_card("Time Range")

        layout = QGridLayout()
        layout.setHorizontalSpacing(12)
        layout.setVerticalSpacing(14)

        self.start_time_stepper = TimeStepper(default_seconds=0)
        self.end_time_stepper = TimeStepper(default_seconds=0)

        self.start_time_stepper.value_changed.connect(self.sync_time_range)
        self.end_time_stepper.value_changed.connect(self.sync_time_range)

        self.time_hint = QLabel("Select a video first. Time range is locked before loading.")
        self.time_hint.setObjectName("Hint")

        layout.addWidget(QLabel("Start"), 0, 0)
        layout.addWidget(self.start_time_stepper, 0, 1)

        layout.addWidget(QLabel("End"), 1, 0)
        layout.addWidget(self.end_time_stepper, 1, 1)

        layout.addWidget(self.time_hint, 2, 0, 1, 2)

        layout.setColumnStretch(1, 1)

        card.layout().addLayout(layout)

        return card

    def create_action_card(self):
        card = self.create_card("Convert")

        self.convert_button = QPushButton("Convert to GIF")
        self.convert_button.setObjectName("PrimaryButton")
        self.convert_button.clicked.connect(self.start_conversion)

        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)

        self.status_label = QLabel("Ready. Select a video to begin.")
        self.status_label.setObjectName("Hint")

        self.result_label = QLabel("Output: -")
        self.result_label.setObjectName("Result")

        card.layout().addWidget(self.convert_button)
        card.layout().addWidget(self.progress_bar)
        card.layout().addWidget(self.status_label)
        card.layout().addWidget(self.result_label)

        return card

    def create_preview_card(self):
        card = QFrame()
        card.setObjectName("PreviewCard")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(14)

        title = QLabel("Preview")
        title.setObjectName("CardTitle")

        self.video_widget = QVideoWidget()
        self.video_widget.setObjectName("Video")
        self.video_widget.setMinimumHeight(500)
        self.video_widget.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.video_widget.setAspectRatioMode(Qt.AspectRatioMode.KeepAspectRatio)

        self.media_player.setVideoOutput(self.video_widget)

        player_row = QHBoxLayout()
        player_row.setSpacing(10)

        self.current_time_label = QLabel("00:00:00")
        self.current_time_label.setObjectName("TimeLabel")

        self.preview_slider = QSlider(Qt.Orientation.Horizontal)
        self.preview_slider.setObjectName("PreviewSlider")
        self.preview_slider.setRange(0, 0)
        self.preview_slider.setEnabled(False)

        self.total_time_label = QLabel("00:00:00")
        self.total_time_label.setObjectName("TimeLabel")

        self.preview_slider.sliderPressed.connect(self.on_preview_slider_pressed)
        self.preview_slider.sliderReleased.connect(self.on_preview_slider_released)
        self.preview_slider.sliderMoved.connect(self.on_preview_slider_moved)

        player_row.addWidget(self.current_time_label)
        player_row.addWidget(self.preview_slider, 1)
        player_row.addWidget(self.total_time_label)

        control_row = QHBoxLayout()
        control_row.setSpacing(12)

        self.play_button = QPushButton("Play")
        self.play_button.setEnabled(False)
        self.play_button.clicked.connect(self.toggle_preview)

        self.stop_button = QPushButton("Stop")
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.stop_preview)

        control_row.addWidget(self.play_button)
        control_row.addWidget(self.stop_button)
        control_row.addStretch()

        self.preview_hint = QLabel("No video selected.")
        self.preview_hint.setObjectName("Hint")

        layout.addWidget(title)
        layout.addWidget(self.video_widget, 1)
        layout.addLayout(player_row)
        layout.addLayout(control_row)
        layout.addWidget(self.preview_hint)

        return card

    def apply_styles(self):
        self.setStyleSheet(
            """
            #Root {
                background-color: #0f1117;
            }

            #ToolScroll {
                background-color: transparent;
                border: none;
            }

            #ToolPanel {
                background-color: transparent;
            }

            QScrollBar:vertical {
                background: transparent;
                width: 10px;
                margin: 8px 2px 8px 2px;
            }

            QScrollBar::handle:vertical {
                background: #3b4354;
                min-height: 48px;
                border-radius: 5px;
            }

            QScrollBar::handle:vertical:hover {
                background: #5b6578;
            }

            QScrollBar::add-line:vertical,
            QScrollBar::sub-line:vertical {
                height: 0px;
                background: transparent;
            }

            QScrollBar::add-page:vertical,
            QScrollBar::sub-page:vertical {
                background: transparent;
            }

            QScrollBar:horizontal {
                background: transparent;
                height: 10px;
                margin: 2px 8px 2px 8px;
            }

            QScrollBar::handle:horizontal {
                background: #3b4354;
                min-width: 48px;
                border-radius: 5px;
            }

            QScrollBar::handle:horizontal:hover {
                background: #5b6578;
            }

            QScrollBar::add-line:horizontal,
            QScrollBar::sub-line:horizontal {
                width: 0px;
                background: transparent;
            }

            QScrollBar::add-page:horizontal,
            QScrollBar::sub-page:horizontal {
                background: transparent;
            }

            QLabel {
                color: #f4f4f5;
                font-size: 14px;
            }

            #Title {
                font-size: 34px;
                font-weight: 800;
                color: #ffffff;
            }

            #Subtitle {
                color: #a1a1aa;
                font-size: 13px;
            }

            #Card,
            #PreviewCard {
                background-color: #181b23;
                border: 1px solid #2a2f3a;
                border-radius: 18px;
            }

            #CardTitle {
                font-size: 18px;
                font-weight: 700;
                color: #ffffff;
            }

            #Hint {
                color: #9ca3af;
                font-size: 12px;
            }

            #Result {
                color: #d1d5db;
                font-size: 13px;
            }

            #TimeLabel {
                color: #d1d5db;
                font-size: 12px;
                min-width: 58px;
            }

            QLineEdit {
                background-color: #f8fafc;
                color: #111827;
                border: 1px solid #cbd5e1;
                border-radius: 10px;
                padding: 8px 10px;
                min-height: 30px;
                selection-background-color: #111827;
                selection-color: #ffffff;
            }

            QLineEdit:disabled {
                background-color: #374151;
                color: #9ca3af;
                border: 1px solid #4b5563;
            }

            #StepperInput {
                font-weight: 700;
                padding: 8px 6px;
            }

            QComboBox {
                background-color: #f8fafc;
                color: #111827;
                border: 1px solid #cbd5e1;
                border-radius: 10px;
                padding: 8px 10px;
                min-height: 30px;
            }

            QComboBox QAbstractItemView {
                background-color: #ffffff;
                color: #111827;
                selection-background-color: #111827;
                selection-color: #ffffff;
                border: 1px solid #cbd5e1;
                outline: 0;
            }

            QPushButton {
                background-color: #2b3240;
                color: #ffffff;
                border: 1px solid #3e4658;
                border-radius: 10px;
                padding: 8px 14px;
                min-height: 30px;
                font-weight: 600;
            }

            QPushButton:hover {
                background-color: #3a4254;
            }

            QPushButton:pressed {
                background-color: #1f2530;
            }

            QPushButton:disabled {
                background-color: #1f2430;
                color: #6b7280;
                border-color: #2b3240;
            }

            #MiniButton {
                background-color: #eef2ff;
                color: #111827;
                border: 1px solid #c7d2fe;
                border-radius: 10px;
                padding: 0px;
                font-size: 18px;
                font-weight: 900;
            }

            #MiniButton:hover {
                background-color: #dbeafe;
            }

            #MiniButton:disabled {
                background-color: #374151;
                color: #6b7280;
                border-color: #4b5563;
            }

            #PrimaryButton {
                background-color: #f9fafb;
                color: #111827;
                border: 1px solid #ffffff;
                border-radius: 14px;
                padding: 14px;
                font-size: 16px;
                font-weight: 800;
            }

            #PrimaryButton:hover {
                background-color: #e5e7eb;
            }

            #PrimaryButton:disabled {
                background-color: #374151;
                color: #9ca3af;
                border-color: #4b5563;
            }

            QCheckBox {
                color: #f4f4f5;
                spacing: 8px;
                font-weight: 600;
            }

            QProgressBar {
                background-color: #0f1117;
                color: #ffffff;
                border: 1px solid #2a2f3a;
                border-radius: 10px;
                height: 24px;
                text-align: center;
            }

            QProgressBar::chunk {
                background-color: #f9fafb;
                border-radius: 10px;
            }

            #Video {
                background-color: #000000;
                border: 1px solid #2a2f3a;
                border-radius: 14px;
            }

            #PreviewSlider {
                min-height: 22px;
            }

            #PreviewSlider::groove:horizontal {
                height: 7px;
                background: #0f1117;
                border: 1px solid #2a2f3a;
                border-radius: 4px;
            }

            #PreviewSlider::sub-page:horizontal {
                background: #f9fafb;
                border-radius: 4px;
            }

            #PreviewSlider::add-page:horizontal {
                background: #2b3240;
                border-radius: 4px;
            }

            #PreviewSlider::handle:horizontal {
                background: #ffffff;
                border: 1px solid #cbd5e1;
                width: 15px;
                height: 15px;
                margin: -5px 0px;
                border-radius: 8px;
            }

            #PreviewSlider::handle:horizontal:hover {
                background: #dbeafe;
            }

            #PreviewSlider:disabled::groove:horizontal {
                background: #1f2430;
                border-color: #2b3240;
            }

            #PreviewSlider:disabled::handle:horizontal {
                background: #4b5563;
                border-color: #4b5563;
            }
            """
        )

    def set_time_controls_enabled(self, enabled: bool):
        self.start_time_stepper.set_time_enabled(enabled)
        self.end_time_stepper.set_time_enabled(enabled)

    def set_preview_controls_enabled(self, enabled: bool):
        self.preview_slider.setEnabled(enabled)
        self.play_button.setEnabled(enabled)
        self.stop_button.setEnabled(enabled)

    def update_convert_button_state(self):
        ready = (
            self.input_path is not None
            and self.video_duration_seconds is not None
            and not self.is_converting
        )

        self.convert_button.setEnabled(ready)

    def select_input_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Video File",
            "",
            "Video Files (*.mp4 *.mov *.mkv *.avi);;All Files (*)",
        )

        if not file_path:
            return

        self.input_path = Path(file_path)
        self.input_path_input.setText(str(self.input_path))

        default_output = build_default_output_path(self.input_path)

        if not self.output_path_input.text().strip():
            self.output_path_input.setText(str(default_output))

        self.video_duration_seconds = None
        self.player_duration_ms = 0
        self.waiting_for_qt_duration = True
        self.is_slider_dragging = False

        self.set_time_controls_enabled(False)
        self.set_preview_controls_enabled(False)

        self.start_time_stepper.set_seconds(0, emit_signal=False)
        self.end_time_stepper.set_seconds(0, emit_signal=False)

        self.reset_preview_slider()

        self.status_label.setText("Input loaded. Reading video duration...")
        self.time_hint.setText("Reading full video length...")
        self.preview_hint.setText(self.input_path.name)

        self.media_player.stop()
        self.media_player.setSource(QUrl.fromLocalFile(str(self.input_path.resolve())))

        ffprobe_duration = get_video_duration_seconds(self.input_path)

        if ffprobe_duration is not None:
            self.apply_video_duration(ffprobe_duration, source="ffprobe")
            self.waiting_for_qt_duration = False

        self.set_preview_controls_enabled(True)
        self.update_convert_button_state()

    def reset_preview_slider(self):
        self.preview_slider.setRange(0, 0)
        self.preview_slider.setValue(0)
        self.current_time_label.setText("00:00:00")
        self.total_time_label.setText("00:00:00")
        self.play_button.setText("Play")

    def on_qt_duration_changed(self, duration_ms: int):
        if duration_ms > 0:
            self.player_duration_ms = duration_ms
            self.set_preview_duration(duration_ms)

        if not self.waiting_for_qt_duration:
            return

        if duration_ms <= 0:
            return

        duration_seconds = max(1, int(round(duration_ms / 1000)))
        self.apply_video_duration(duration_seconds, source="Qt MediaPlayer")
        self.waiting_for_qt_duration = False

    def apply_video_duration(self, duration_seconds: int, source: str):
        self.video_duration_seconds = max(1, int(duration_seconds))

        self.start_time_stepper.set_maximum_seconds(max(0, self.video_duration_seconds - 1))
        self.end_time_stepper.set_maximum_seconds(self.video_duration_seconds)

        self.start_time_stepper.set_seconds(0, emit_signal=False)
        self.end_time_stepper.set_seconds(self.video_duration_seconds, emit_signal=False)

        self.set_time_controls_enabled(True)

        duration_text = seconds_to_hms(self.video_duration_seconds)

        if self.player_duration_ms <= 0:
            self.player_duration_ms = self.video_duration_seconds * 1000
            self.set_preview_duration(self.player_duration_ms)

        self.time_hint.setText(f"Default range: full video length, 00:00:00 → {duration_text}")
        self.status_label.setText(f"Video duration loaded: {duration_text} ({source})")
        self.preview_hint.setText(f"{self.input_path.name} · Duration: {duration_text}")

        self.update_convert_button_state()

    def set_preview_duration(self, duration_ms: int):
        duration_ms = max(0, int(duration_ms))

        self.preview_slider.setRange(0, duration_ms)
        self.total_time_label.setText(self.format_ms(duration_ms))

        if duration_ms > 0:
            self.preview_slider.setEnabled(True)

    def on_player_position_changed(self, position_ms: int):
        if not self.is_slider_dragging:
            self.preview_slider.setValue(position_ms)

        self.current_time_label.setText(self.format_ms(position_ms))

    def on_preview_slider_pressed(self):
        self.is_slider_dragging = True

    def on_preview_slider_moved(self, value: int):
        self.current_time_label.setText(self.format_ms(value))

    def on_preview_slider_released(self):
        self.is_slider_dragging = False
        self.media_player.setPosition(self.preview_slider.value())

    def on_playback_state_changed(self, state):
        if state == QMediaPlayer.PlaybackState.PlayingState:
            self.play_button.setText("Pause")
        else:
            self.play_button.setText("Play")

    def format_ms(self, ms: int) -> str:
        seconds = max(0, int(round(ms / 1000)))
        return seconds_to_hms(seconds)

    def sync_time_range(self):
        if self.video_duration_seconds is None:
            return

        start = self.start_time_stepper.seconds()
        end = self.end_time_stepper.seconds()

        if end > start:
            return

        if start >= self.video_duration_seconds:
            new_start = max(0, self.video_duration_seconds - 1)
            self.start_time_stepper.set_seconds(new_start, emit_signal=False)
            self.end_time_stepper.set_seconds(self.video_duration_seconds, emit_signal=False)
        else:
            self.end_time_stepper.set_seconds(start + 1, emit_signal=False)

    def select_output_file(self):
        default_path = self.output_path_input.text().strip()

        if not default_path and self.input_path:
            default_path = str(build_default_output_path(self.input_path))

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Select Output GIF",
            default_path,
            "GIF Files (*.gif);;All Files (*)",
        )

        if not file_path:
            return

        self.output_path_input.setText(str(normalize_gif_path(file_path)))

    def toggle_preview(self):
        if self.input_path is None:
            return

        if self.media_player.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.media_player.pause()
        else:
            self.media_player.play()

    def stop_preview(self):
        self.media_player.stop()
        self.media_player.setPosition(0)
        self.preview_slider.setValue(0)
        self.current_time_label.setText("00:00:00")
        self.play_button.setText("Play")

    def on_auto_fit_toggled(self, checked):
        if checked:
            self.apply_auto_config()
        else:
            self.auto_config_hint.setText("Manual: using current GIF settings.")

    def apply_auto_config_if_enabled(self):
        if self.auto_fit_check.isChecked():
            self.apply_auto_config()

    def apply_auto_config(self):
        target_bytes = self.get_target_bytes()
        target_mb = target_bytes / (1024 * 1024)

        if target_mb <= 0.5:
            fps = 5
            scale = 35
            quality = "Low"
        elif target_mb <= 1:
            fps = 6
            scale = 45
            quality = "Low"
        elif target_mb <= 3:
            fps = 8
            scale = 60
            quality = "Medium"
        elif target_mb <= 5:
            fps = 10
            scale = 70
            quality = "Medium"
        elif target_mb <= 10:
            fps = 12
            scale = 85
            quality = "Medium"
        elif target_mb <= 20:
            fps = 15
            scale = 100
            quality = "High"
        else:
            fps = 20
            scale = 100
            quality = "High"

        self.fps_stepper.set_value(fps)
        self.scale_stepper.set_value(scale)
        self.quality_box.setCurrentText(quality)

        self.auto_config_hint.setText(
            f"Auto: {fps} FPS · {scale}% scale · {quality}"
        )

    def get_target_bytes(self):
        return size_to_bytes(
            value=self.target_size_stepper.value(),
            unit=self.target_unit_box.currentText(),
        )

    def get_output_path(self):
        text = self.output_path_input.text().strip()

        if text:
            return normalize_gif_path(text)

        if self.input_path:
            return build_default_output_path(self.input_path)

        raise ValueError("Please select an output path.")

    def validate_time_range(self):
        if self.video_duration_seconds is None:
            raise ValueError("Video duration is not loaded yet.")

        start = self.start_time_stepper.seconds()
        end = self.end_time_stepper.seconds()

        if end <= start:
            raise ValueError("End time must be greater than start time.")

        if end > self.video_duration_seconds:
            raise ValueError("End time cannot exceed video duration.")

    def start_conversion(self):
        if self.input_path is None:
            QMessageBox.warning(self, "No input file", "Please select a video file first.")
            return

        try:
            self.validate_time_range()

            output_path = self.get_output_path()

            self.worker_thread = QThread()
            self.worker = ConvertWorker(
                input_path=self.input_path,
                output_path=output_path,
                fps=self.fps_stepper.value(),
                scale_percent=self.scale_stepper.value(),
                quality=self.quality_box.currentText().lower(),
                start_time=self.start_time_stepper.text(),
                end_time=self.end_time_stepper.text(),
                auto_fit=self.auto_fit_check.isChecked(),
                target_bytes=self.get_target_bytes() if self.auto_fit_check.isChecked() else None,
            )

            self.worker.moveToThread(self.worker_thread)

            self.worker_thread.started.connect(self.worker.run)

            self.worker.progress.connect(self.on_conversion_progress)
            self.worker.finished.connect(self.on_conversion_finished)
            self.worker.failed.connect(self.on_conversion_failed)

            self.worker.finished.connect(self.worker_thread.quit)
            self.worker.failed.connect(self.worker_thread.quit)

            self.worker.finished.connect(self.worker.deleteLater)
            self.worker.failed.connect(self.worker.deleteLater)

            self.worker_thread.finished.connect(self.worker_thread.deleteLater)
            self.worker_thread.finished.connect(self.clear_worker_refs)

            self.set_conversion_state(True)

            self.worker_thread.start()

        except Exception as exc:
            QMessageBox.critical(self, "Error", str(exc))

    def set_conversion_state(self, is_converting):
        self.is_converting = is_converting

        if is_converting:
            self.convert_button.setEnabled(False)
            self.progress_bar.setValue(0)
            self.status_label.setText("Starting conversion...")
        else:
            self.update_convert_button_state()

    def on_conversion_progress(self, percent, message):
        self.progress_bar.setValue(percent)
        self.status_label.setText(message)

    def on_conversion_finished(self, result):
        self.set_conversion_state(False)

        output_path = Path(result["path"])
        size_text = format_file_size(result["size_bytes"])
        preset = result["preset"]

        status = (
            f"Done: {preset['fps']} FPS · "
            f"{preset['scale_percent']}% scale · "
            f"{preset['quality']} quality"
        )

        if result["target_bytes"] is not None:
            target_text = format_file_size(result["target_bytes"])

            if result["matched"]:
                status += f" · Target met: {target_text}"
            else:
                status += f" · Best effort, target was {target_text}"

        self.progress_bar.setValue(100)
        self.status_label.setText(status)
        self.result_label.setText(f"Output: {output_path} ({size_text})")

        QMessageBox.information(
            self,
            "Done",
            f"GIF conversion completed.\n\nOutput:\n{output_path}\n\nSize: {size_text}",
        )

    def on_conversion_failed(self, error_message):
        self.set_conversion_state(False)

        self.progress_bar.setValue(0)
        self.status_label.setText("Conversion failed.")

        QMessageBox.critical(
            self,
            "Conversion failed",
            error_message,
        )

    def clear_worker_refs(self):
        self.worker_thread = None
        self.worker = None


def run_app():
    app = QApplication(sys.argv)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())