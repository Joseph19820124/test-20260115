"""
Google Drive API 工具类

支持两种认证方式:
1. OAuth 2.0 (个人账号推荐) - 使用 oauth_config.json
2. Service Account (企业账号) - 使用 service_account.json

使用方法:
    # OAuth 方式 (默认)
    gd = GDrive()

    # Service Account 方式
    gd = GDrive(auth_type='service_account')

    # 上传文件
    gd.upload_file('test.txt')  # 使用配置中的默认文件夹
    gd.upload_file('test.txt', folder_id='xxx')  # 指定文件夹
"""

from google.oauth2 import service_account
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload
import io
import os
import json

SCOPES = ['https://www.googleapis.com/auth/drive']
SERVICE_ACCOUNT_FILE = 'service_account.json'
OAUTH_CONFIG_FILE = 'oauth_config.json'


class GDrive:
    def __init__(self, auth_type='oauth', config_file=None):
        """
        初始化 Google Drive 服务

        Args:
            auth_type: 认证类型，'oauth' 或 'service_account'
            config_file: 配置文件路径，默认根据 auth_type 自动选择
        """
        self.default_folder_id = None

        # 获取脚本所在目录
        script_dir = os.path.dirname(os.path.abspath(__file__))

        if auth_type == 'oauth':
            config_file = config_file or os.path.join(script_dir, OAUTH_CONFIG_FILE)
            creds = self._load_oauth_credentials(config_file)
        elif auth_type == 'service_account':
            config_file = config_file or os.path.join(script_dir, SERVICE_ACCOUNT_FILE)
            creds = self._load_service_account_credentials(config_file)
        else:
            raise ValueError(f"不支持的认证类型: {auth_type}")

        self.service = build('drive', 'v3', credentials=creds)

    def _load_oauth_credentials(self, config_file):
        """加载 OAuth 凭据"""
        if not os.path.exists(config_file):
            raise FileNotFoundError(
                f"找不到 {config_file}\n"
                "请创建 oauth_config.json 文件，格式如下:\n"
                '{\n'
                '  "client_id": "YOUR_CLIENT_ID",\n'
                '  "client_secret": "YOUR_CLIENT_SECRET",\n'
                '  "refresh_token": "YOUR_REFRESH_TOKEN",\n'
                '  "folder_id": "YOUR_DEFAULT_FOLDER_ID"\n'
                '}'
            )

        with open(config_file, 'r') as f:
            config = json.load(f)

        # 支持两种配置格式
        if 'GoogleDrive' in config:
            config = config['GoogleDrive']
            client_id = config.get('ClientId')
            client_secret = config.get('ClientSecret')
            refresh_token = config.get('RefreshToken')
            self.default_folder_id = config.get('FolderId')
        else:
            client_id = config.get('client_id')
            client_secret = config.get('client_secret')
            refresh_token = config.get('refresh_token')
            self.default_folder_id = config.get('folder_id')

        if not all([client_id, client_secret, refresh_token]):
            raise ValueError("OAuth 配置不完整，需要 client_id, client_secret, refresh_token")

        return Credentials(
            token=None,
            refresh_token=refresh_token,
            token_uri="https://oauth2.googleapis.com/token",
            client_id=client_id,
            client_secret=client_secret
        )

    def _load_service_account_credentials(self, config_file):
        """加载 Service Account 凭据"""
        if not os.path.exists(config_file):
            raise FileNotFoundError(
                f"找不到 {config_file}\n"
                "请从 Google Cloud Console 下载 Service Account 密钥文件"
            )

        return service_account.Credentials.from_service_account_file(
            config_file, scopes=SCOPES
        )

    def list_files(self, folder_id=None, page_size=100):
        """
        列出文件

        Args:
            folder_id: 文件夹 ID，为 None 时列出所有可访问的文件
            page_size: 返回数量限制

        Returns:
            文件列表 [{'id': ..., 'name': ..., 'mimeType': ...}, ...]
        """
        query = None
        if folder_id:
            query = f"'{folder_id}' in parents"

        results = self.service.files().list(
            q=query,
            pageSize=page_size,
            fields="files(id, name, mimeType, size, modifiedTime)"
        ).execute()

        return results.get('files', [])

    def upload_file(self, local_path, drive_filename=None, folder_id=None, mime_type=None):
        """
        上传文件

        Args:
            local_path: 本地文件路径
            drive_filename: Drive 上的文件名，默认使用本地文件名
            folder_id: 目标文件夹 ID，默认使用配置中的 folder_id
            mime_type: MIME 类型，默认自动检测

        Returns:
            上传后的文件信息 {'id': ..., 'name': ..., 'webViewLink': ...}
        """
        if not os.path.exists(local_path):
            raise FileNotFoundError(f"本地文件不存在: {local_path}")

        if drive_filename is None:
            drive_filename = os.path.basename(local_path)

        # 使用默认文件夹
        if folder_id is None:
            folder_id = self.default_folder_id

        file_metadata = {'name': drive_filename}
        if folder_id:
            file_metadata['parents'] = [folder_id]

        media = MediaFileUpload(local_path, mimetype=mime_type, resumable=True)

        file = self.service.files().create(
            body=file_metadata,
            media_body=media,
            fields='id, name, webViewLink',
            supportsAllDrives=True
        ).execute()

        print(f"上传成功: {file['name']}")
        print(f"文件 ID: {file['id']}")
        if 'webViewLink' in file:
            print(f"链接: {file['webViewLink']}")

        return file

    def download_file(self, file_id, local_path):
        """
        下载文件

        Args:
            file_id: Google Drive 文件 ID
            local_path: 本地保存路径
        """
        request = self.service.files().get_media(fileId=file_id)

        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)

        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status:
                print(f"下载进度: {int(status.progress() * 100)}%")

        with open(local_path, 'wb') as f:
            f.write(fh.getvalue())

        print(f"下载完成: {local_path}")

    def create_folder(self, folder_name, parent_folder_id=None):
        """
        创建文件夹

        Args:
            folder_name: 文件夹名称
            parent_folder_id: 父文件夹 ID

        Returns:
            新文件夹的 ID
        """
        if parent_folder_id is None:
            parent_folder_id = self.default_folder_id

        file_metadata = {
            'name': folder_name,
            'mimeType': 'application/vnd.google-apps.folder'
        }
        if parent_folder_id:
            file_metadata['parents'] = [parent_folder_id]

        folder = self.service.files().create(
            body=file_metadata,
            fields='id, name'
        ).execute()

        print(f"文件夹创建成功: {folder['name']} (ID: {folder['id']})")
        return folder['id']

    def delete_file(self, file_id):
        """
        删除文件或文件夹

        Args:
            file_id: 文件/文件夹 ID
        """
        self.service.files().delete(fileId=file_id).execute()
        print(f"删除成功: {file_id}")

    def get_file_info(self, file_id):
        """
        获取文件详细信息

        Args:
            file_id: 文件 ID

        Returns:
            文件信息字典
        """
        return self.service.files().get(
            fileId=file_id,
            fields='id, name, mimeType, size, modifiedTime, webViewLink, webContentLink'
        ).execute()

    def search_files(self, query_name, folder_id=None):
        """
        搜索文件

        Args:
            query_name: 搜索关键词
            folder_id: 限定在某个文件夹内搜索

        Returns:
            匹配的文件列表
        """
        query = f"name contains '{query_name}'"
        if folder_id:
            query += f" and '{folder_id}' in parents"

        results = self.service.files().list(
            q=query,
            fields="files(id, name, mimeType)"
        ).execute()

        return results.get('files', [])

    def download_folder(self, folder_id, local_path, export_formats=None):
        """
        递归下载整个文件夹

        Args:
            folder_id: Google Drive 文件夹 ID
            local_path: 本地保存路径
            export_formats: Google 文档导出格式
        """
        if export_formats is None:
            export_formats = {
                'application/vnd.google-apps.document': ('application/pdf', '.pdf'),
                'application/vnd.google-apps.spreadsheet': (
                    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', '.xlsx'
                ),
                'application/vnd.google-apps.presentation': ('application/pdf', '.pdf'),
                'application/vnd.google-apps.drawing': ('application/pdf', '.pdf'),
            }

        os.makedirs(local_path, exist_ok=True)
        files = self.list_files(folder_id=folder_id)

        for item in files:
            item_name = item['name']
            item_id = item['id']
            mime_type = item['mimeType']
            item_path = os.path.join(local_path, item_name)

            if mime_type == 'application/vnd.google-apps.folder':
                print(f"进入文件夹: {item_name}")
                self.download_folder(item_id, item_path, export_formats)
            elif mime_type in export_formats:
                export_mime, extension = export_formats[mime_type]
                export_path = item_path + extension
                self._export_google_doc(item_id, export_path, export_mime)
            elif mime_type.startswith('application/vnd.google-apps.'):
                print(f"跳过不支持的类型: {item_name} ({mime_type})")
            else:
                self.download_file(item_id, item_path)

        print(f"文件夹下载完成: {local_path}")

    def _export_google_doc(self, file_id, local_path, mime_type):
        """导出 Google 文档为指定格式"""
        request = self.service.files().export_media(fileId=file_id, mimeType=mime_type)

        fh = io.BytesIO()
        downloader = MediaIoBaseDownload(fh, request)

        done = False
        while not done:
            status, done = downloader.next_chunk()
            if status:
                print(f"导出进度: {int(status.progress() * 100)}%")

        with open(local_path, 'wb') as f:
            f.write(fh.getvalue())

        print(f"导出完成: {local_path}")


if __name__ == '__main__':
    import sys

    # 命令行使用: python gdrive.py upload <file_path> [folder_id]
    if len(sys.argv) >= 3 and sys.argv[1] == 'upload':
        gd = GDrive()
        file_path = sys.argv[2]
        folder_id = sys.argv[3] if len(sys.argv) > 3 else None
        gd.upload_file(file_path, folder_id=folder_id)

    elif len(sys.argv) >= 2 and sys.argv[1] == 'list':
        gd = GDrive()
        folder_id = sys.argv[2] if len(sys.argv) > 2 else None
        print("=== 文件列表 ===")
        files = gd.list_files(folder_id=folder_id)
        for f in files:
            ftype = 'D' if f['mimeType'] == 'application/vnd.google-apps.folder' else 'F'
            print(f"  [{ftype}] {f['name']} ({f['id']})")

    else:
        print("用法:")
        print("  python gdrive.py list [folder_id]     # 列出文件")
        print("  python gdrive.py upload <file> [folder_id]  # 上传文件")
        print()
        print("示例:")
        print("  python gdrive.py list")
        print("  python gdrive.py upload ./test.txt")
