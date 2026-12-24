'''
main desktop app. imports all other modules and integrates them into one clean pyside6 ui
'''

from PySide6.QtWidgets import (
    QApplication,
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QFileDialog,
    QListWidget,
    QLineEdit,
    QProgressDialog,
    QTextEdit,
    QMessageBox
)
from PySide6.QtCore import Qt, QThread, Signal, QThreadPool, QRunnable, Slot, QObject
from PySide6.QtGui import QFont
from chromadb.errors import NotFoundError

import wtr_data
import wtr_model
import wtr_config
import wtr_cloud

# idk why i have a logger in the ui ( i can just show messageboxes ) ( delete this later )
import logging
logging.basicConfig(
    level=wtr_config.CONFIG["app_settings"]["debug_level"],
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# basic multithreading with pyside8 for querying and building the collections ( need to add one for cloud upload aswell )
class WorkerSignals(QObject):
    finished = Signal(object)
    error = Signal(str)

class BuildWorker(QRunnable):
    def __init__(self, file_path:str, what:str="pdf"):
        super().__init__()
        self.what = what
        self.file_path = file_path
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        if self.what == "pdf":
            try:
                result = wtr_data.build(self.file_path)
                self.signals.finished.emit(result)
            except Exception as e:
                self.signals.error.emit(str(e))

class QueryWorker(QRunnable):
    def __init__(self, query:str, n:int, coll_name:str):
        super().__init__()
        self.query = query
        self.n = n
        self.coll_name = coll_name
        self.signals = WorkerSignals()

    @Slot()
    def run(self):
        try:
            result = wtr_model.answer(self.query, self.n, self.coll_name)
            self.signals.finished.emit(str(result))
        except Exception as e:
            self.signals.error.emit(str(e))

# main gui class
class GUI(QMainWindow):
    # the ui
    def __init__(self):
        self.curr_coll = ""

        super().__init__()
        self.setWindowTitle("wheretoread")
        self.resize(1024, 768)

        self.chroma_cl = wtr_data.cl

        self.main_layout = QVBoxLayout()
        window = QWidget()
        window.setLayout(self.main_layout)

        self.popup = None

        self.main_layout.addWidget(QLabel("wheretoread", font=QFont("Segoe UI", 16)), alignment=Qt.AlignmentFlag.AlignHCenter)
        self.curr_coll_label = QLabel("Current collection: NULL")
        self.main_layout.addWidget(self.curr_coll_label)

        self.sync_coll_to_cloud_btn = QPushButton("Sync collection to cloud")
        self.sync_coll_to_cloud_btn.clicked.connect(
            lambda: (wtr_cloud.sync_local_to_cloud(self.curr_coll), QMessageBox.information(None, "Info", "Synced cloud collection locally"))
            )
        self.sync_coll_to_cloud_btn.setDisabled(True)
        self.main_layout.addWidget(self.sync_coll_to_cloud_btn)

        self.sync_cloud_to_coll_btn = QPushButton("Sync cloud to collection")
        self.sync_cloud_to_coll_btn.setDisabled(True)
        self.sync_cloud_to_coll_btn.clicked.connect(self.sync_c2l)
        self.main_layout.addWidget(self.sync_cloud_to_coll_btn)

        self.load_coll_widget = QWidget()
        self.load_coll_layout = QVBoxLayout()
        self.load_coll_widget.setLayout(self.load_coll_layout)

        file_upload = QPushButton("Upload document")
        file_upload.clicked.connect(self.open_file_dialog)
        self.load_coll_layout.addWidget(file_upload)

        self.collections_list = QListWidget()
        self.collections_list.addItems([c for c in wtr_config.CONFIG["collections"]])
        self.collections_list.setCurrentRow(0)
        self.collections_list.setMaximumHeight(100)
        self.load_coll_layout.addWidget(self.collections_list)

        load_collection_button = QPushButton("Use this collection")
        load_collection_button.clicked.connect(self.load_collection)
        self.load_coll_layout.addWidget(load_collection_button)

        self.load_coll_layout.addStretch()
        self.main_layout.addWidget(self.load_coll_widget)

        self.chat_widget = QWidget()
        self.chat_layout = QVBoxLayout()
        self.chat_widget.setLayout(self.chat_layout)

        self.chat_layout.addWidget(QLabel("Ask", font=QFont("Segoe UI", 13)))

        self.chat_input = QLineEdit()
        self.chat_input.returnPressed.connect(self.ui_answer)
        self.chat_layout.addWidget(self.chat_input)

        self.chat_submit_btn = QPushButton("Query")
        self.chat_submit_btn.clicked.connect(self.ui_answer)
        self.chat_layout.addWidget(self.chat_submit_btn)

        self.chat_layout.addWidget(QLabel("Response:"))
        self.chat_answer = QTextEdit(overwriteMode=False)
        self.chat_layout.addWidget(self.chat_answer)

        self.chat_layout.addStretch()
        self.chat_widget.setDisabled(True)
        self.main_layout.addWidget(self.chat_widget)

        self.main_layout.addStretch()
        self.setCentralWidget(window)

    # signal function when any background task finishes
    def bg_task_finished(self, result):
        self.popup.close()

        if self.cur_bg_task_finished == "build":
            self.collections_list.clear()
            self.collections_list.addItems([c.name for c in self.chroma_cl.list_collections()])
        elif self.cur_bg_task_finished == "answer":
            self.chat_answer.setMarkdown(result)

    # open file dialog for adding new pdfs
    def open_file_dialog(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Select document", "",
            "PDF (*.pdf)"
        )

        if file_path:
            logger.info(f"Got file: {file_path}")

            self.popup = QProgressDialog("Building vectors...", None, 0, 0, self)
            self.popup.setWindowTitle("Building...")
            self.popup.setWindowModality(Qt.WindowModal)
            self.popup.setCancelButton(None)
            self.popup.setMinimumDuration(0)
            self.popup.show()

            self.f = BuildWorker(file_path)
            self.f.signals.finished.connect(self.bg_task_finished)
            self.cur_bg_task_finished = "build"
            QThreadPool.globalInstance().start(self.f)

    # syncs cloud to local and shows a message box
    def sync_c2l(self):
        self.curr_coll = self.collections_list.currentItem().text()
        wtr_cloud.sync_cloud_to_local(self.curr_coll)
        QMessageBox.information(None, "Info", "Synced cloud collection locally")

    # loads the selected collection in a very ui fashion
    def load_collection(self):
        self.curr_coll = self.collections_list.currentItem().text()
        try:
            self.chroma_cl.get_collection(self.curr_coll)

            self.main_layout.removeWidget(self.load_coll_widget)
            self.load_coll_widget.deleteLater()

            self.curr_coll_label.setText(f"Current collection: {self.curr_coll}")
            self.sync_cloud_to_coll_btn.setDisabled(False)
            self.sync_coll_to_cloud_btn.setDisabled(False)

            self.chat_widget.setEnabled(True)
        except NotFoundError:
            QMessageBox.warning(None, "Error", "You might have to sync this collection before loading it")

    # answers user's query
    def ui_answer(self):
        q = self.chat_input.text()

        self.popup = QProgressDialog("Multiplying matrices...", None, 0, 0, self)
        self.popup.setWindowTitle("Thinking...")
        self.popup.setWindowModality(Qt.WindowModal)
        self.popup.setCancelButton(None)
        self.popup.setMinimumDuration(0)
        self.popup.show()

        self.f = QueryWorker(q, 2, self.curr_coll)
        self.f.signals.finished.connect(self.bg_task_finished)
        self.cur_bg_task_finished = "answer"
        QThreadPool.globalInstance().start(self.f)

# main function that gets called in main.py
def run_app():
    try:
        # tries to create/open a new ollama process
        ollama_proc = wtr_model.begin_ollama()

        app = QApplication([])
        app.setStyle("windows")
        window = GUI()
        window.show()
        
        app.exec()
    except Exception as e:
        # handles any error
        logger.error(f"Error in running app: {e}")
    finally:
        # finally terminates the ollama process
        if ollama_proc != None:
            ollama_proc.terminate()