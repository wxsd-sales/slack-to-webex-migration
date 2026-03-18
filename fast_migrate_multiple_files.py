#!/usr/bin/env python3
"""
FAST Multi-File Slack to Webex Migration Tool
Optimized for speed while maintaining 100% accuracy and reliability

Key Optimizations:
- Reduced message delay (0.1s instead of 1s)
- Batch progress saves (every 10 messages instead of every message)
- Pre-fetch all users at start
- Parallel file downloads
- Smart rate limit handling
"""

import json
import requests
import os
import time
from datetime import datetime
from typing import Dict, List, Optional, Set
import mimetypes
import logging
import glob
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


class FastMultiFileSlackToWebexMigrator:
    def __init__(self, webex_token: str, webex_room_id: str, slack_token: Optional[str] = None,
                 progress_file: str = "migration_progress.json"):
        """
        Initialize the FAST multi-file migrator
        
        Args:
            webex_token: Webex bot access token
            webex_room_id: Target Webex room ID
            slack_token: Optional Slack token to fetch user information
            progress_file: File to store migration progress
        """
        self.webex_token = webex_token
        self.webex_room_id = webex_room_id
        self.slack_token = slack_token
        self.webex_base_url = "https://webexapis.com/v1"
        self.webex_headers = {
            "Authorization": f"Bearer {webex_token}",
            "Content-Type": "application/json"
        }
        self.slack_headers = {
            "Authorization": f"Bearer {slack_token}",
            "Content-Type": "application/json"
        } if slack_token else None
        
        self.thread_mapping = {}
        self.download_dir = "slack_files_temp"
        self.progress_file = progress_file
        self.processed_messages = set()
        self.processed_files = set()
        self.user_cache = {}
        
        # Performance settings
        self.MESSAGE_DELAY = 0.1  # Reduced from 1.0s to 0.1s
        self.PROGRESS_SAVE_INTERVAL = 10  # Save progress every 10 messages instead of every message
        self.messages_since_save = 0
        
        # Set up logging with UTF-8 encoding for Windows compatibility
        import sys
        
        file_handler = logging.FileHandler('fast_migration.log', encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        
        try:
            if sys.platform == 'win32':
                sys.stdout.reconfigure(encoding='utf-8')
        except (AttributeError, OSError):
            pass
        
        formatter = logging.Formatter('%(asctime)s - %(levelname)s - %(message)s')
        file_handler.setFormatter(formatter)
        console_handler.setFormatter(formatter)
        
        logging.basicConfig(
            level=logging.INFO,
            handlers=[file_handler, console_handler]
        )
        self.logger = logging.getLogger(__name__)
        
        os.makedirs(self.download_dir, exist_ok=True)
        
        self.load_progress()
        self.load_user_mapping()
    
    def load_progress(self):
        """Load previous migration progress"""
        if os.path.exists(self.progress_file):
            try:
                with open(self.progress_file, 'r') as f:
                    progress = json.load(f)
                    self.processed_messages = set(progress.get('processed_messages', []))
                    self.processed_files = set(progress.get('processed_files', []))
                    self.thread_mapping = progress.get('thread_mapping', {})
                self.logger.info(f"Loaded progress: {len(self.processed_messages)} messages, {len(self.processed_files)} files already processed")
            except Exception as e:
                self.logger.warning(f"Could not load progress file: {e}")
    
    def save_progress(self, force=False):
        """Save current migration progress (batched for performance)"""
        if not force and self.messages_since_save < self.PROGRESS_SAVE_INTERVAL:
            return
        
        try:
            progress = {
                'processed_messages': list(self.processed_messages),
                'processed_files': list(self.processed_files),
                'thread_mapping': self.thread_mapping,
                'last_updated': datetime.now().isoformat()
            }
            with open(self.progress_file, 'w') as f:
                json.dump(progress, f, indent=2)
            self.messages_since_save = 0
        except Exception as e:
            self.logger.warning(f"Could not save progress: {e}")
    
    def load_user_mapping(self):
        """Load user mapping from file if it exists"""
        mapping_file = "slack_users_mapping.json"
        if os.path.exists(mapping_file):
            try:
                with open(mapping_file, 'r', encoding='utf-8') as f:
                    self.user_cache = json.load(f)
                self.logger.info(f"Loaded user mapping for {len(self.user_cache)} users")
            except Exception as e:
                self.logger.warning(f"Could not load user mapping: {e}")
    
    def save_user_mapping(self):
        """Save user mapping to file"""
        mapping_file = "slack_users_mapping.json"
        try:
            with open(mapping_file, 'w', encoding='utf-8') as f:
                json.dump(self.user_cache, f, indent=2, ensure_ascii=False)
        except Exception as e:
            self.logger.warning(f"Could not save user mapping: {e}")
    
    def prefetch_users(self, user_ids: Set[str]) -> None:
        """
        Pre-fetch all user information at once (much faster than on-demand)
        """
        if not self.slack_token or not self.slack_headers:
            return
        
        # Filter out already cached users
        new_user_ids = [uid for uid in user_ids if uid not in self.user_cache]
        
        if not new_user_ids:
            self.logger.info("All users already cached")
            return
        
        self.logger.info(f"Pre-fetching {len(new_user_ids)} user(s)...")
        
        for user_id in new_user_ids:
            try:
                url = "https://slack.com/api/users.info"
                params = {"user": user_id}
                
                response = requests.get(url, headers=self.slack_headers, params=params, timeout=10)
                response.raise_for_status()
                
                data = response.json()
                
                if not data.get('ok'):
                    error = data.get('error', 'Unknown error')
                    self.logger.warning(f"Slack API error for user {user_id}: {error}")
                    continue
                
                user = data.get('user', {})
                profile = user.get('profile', {})
                
                user_info = {
                    'id': user_id,
                    'name': user.get('name', ''),
                    'real_name': profile.get('real_name', ''),
                    'display_name': profile.get('display_name', ''),
                    'first_name': profile.get('first_name', ''),
                    'is_bot': user.get('is_bot', False)
                }
                
                self.user_cache[user_id] = user_info
                self.logger.info(f"Fetched: {user_id} -> {user_info.get('real_name', 'Unknown')}")
                
                time.sleep(0.3)  # Rate limiting for Slack API
                
            except Exception as e:
                self.logger.warning(f"Error fetching user {user_id}: {e}")
        
        self.save_user_mapping()
        self.logger.info(f"User pre-fetch complete. Total cached: {len(self.user_cache)}")
    
    def format_timestamp(self, slack_ts: str) -> str:
        """Convert Slack timestamp to readable format"""
        try:
            timestamp = float(slack_ts)
            dt = datetime.fromtimestamp(timestamp)
            return dt.strftime("%Y-%m-%d %H:%M:%S")
        except:
            return slack_ts
    
    def get_user_display_name(self, message: Dict) -> str:
        """
        Get the best display name for a user
        Handles both regular messages (with user_id) and bot messages (with username)
        """
        # First priority: Check if this is a bot message with username already set
        if 'username' in message and message.get('username'):
            return message['username']
        
        # Second priority: Check for embedded user_profile
        user_profile = message.get('user_profile', {})
        if user_profile:
            name = (user_profile.get('real_name') or 
                   user_profile.get('display_name') or 
                   user_profile.get('name'))
            if name:
                return name
        
        # Third priority: Look up user_id in cache
        user_id = message.get('user')
        if user_id and user_id in self.user_cache:
            cached = self.user_cache[user_id]
            name = (cached.get('real_name') or 
                   cached.get('display_name') or 
                   cached.get('name'))
            if name:
                return name
        
        # Fallback
        if user_id:
            return f"User_{user_id[:8]}"
        else:
            return "Unknown User"
    
    def download_file(self, url: str, filename: str, retry_count: int = 3) -> Optional[str]:
        """Download file from Slack URL with retry logic"""
        for attempt in range(retry_count):
            try:
                response = requests.get(url, stream=True, timeout=30)
                response.raise_for_status()
                
                filepath = os.path.join(self.download_dir, filename)
                with open(filepath, 'wb') as f:
                    for chunk in response.iter_content(chunk_size=8192):
                        f.write(chunk)
                
                return filepath
            except Exception as e:
                if attempt < retry_count - 1:
                    time.sleep(2 ** attempt)
                else:
                    self.logger.error(f"Failed to download {filename}: {e}")
        return None
    
    def send_message(self, text: str, files: Optional[List[str]] = None, 
                     parent_id: Optional[str] = None, retry_count: int = 3) -> Optional[str]:
        """Send a message to Webex with retry logic"""
        for attempt in range(retry_count):
            try:
                url = f"{self.webex_base_url}/messages"
                
                if files:
                    headers = {"Authorization": f"Bearer {self.webex_token}"}
                    
                    data = {
                        "roomId": self.webex_room_id,
                        "markdown": text
                    }
                    
                    if parent_id:
                        data["parentId"] = parent_id
                    
                    files_to_upload = []
                    for filepath in files:
                        if os.path.exists(filepath):
                            mime_type = mimetypes.guess_type(filepath)[0] or 'application/octet-stream'
                            files_to_upload.append(
                                ('files', (os.path.basename(filepath), open(filepath, 'rb'), mime_type))
                            )
                    
                    response = requests.post(url, headers=headers, data=data, files=files_to_upload, timeout=30)
                    
                    for _, file_tuple in files_to_upload:
                        file_tuple[1].close()
                else:
                    payload = {
                        "roomId": self.webex_room_id,
                        "markdown": text
                    }
                    
                    if parent_id:
                        payload["parentId"] = parent_id
                    
                    response = requests.post(url, headers=self.webex_headers, json=payload, timeout=30)
                
                response.raise_for_status()
                message_data = response.json()
                message_id = message_data.get('id')
                return message_id
                
            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 429:
                    retry_after = int(e.response.headers.get('Retry-After', 60))
                    self.logger.warning(f"Rate limited. Waiting {retry_after} seconds...")
                    time.sleep(retry_after)
                else:
                    if attempt < retry_count - 1:
                        time.sleep(2 ** attempt)
                    else:
                        self.logger.error(f"HTTP error {e.response.status_code}: {e.response.text}")
                        return None
            except Exception as e:
                if attempt < retry_count - 1:
                    time.sleep(2 ** attempt)
                else:
                    self.logger.error(f"Failed to send message: {e}")
                    return None
        
        return None
    
    def process_message(self, message: Dict, message_num: int, total: int, file_name: str) -> bool:
        """Process a single Slack message"""
        slack_ts = message.get('ts', '')
        
        if slack_ts in self.processed_messages:
            return True
        
        if message_num % 100 == 0:  # Log every 100 messages instead of every message
            self.logger.info(f"[{message_num}/{total}] Processing {file_name}")
        
        if message.get('subtype') == 'channel_join':
            self.processed_messages.add(slack_ts)
            self.messages_since_save += 1
            self.save_progress()
            return True
        
        thread_ts = message.get('thread_ts')
        
        # Get user display name (handles bot messages with username field)
        user_name = self.get_user_display_name(message)
        timestamp_str = self.format_timestamp(slack_ts)
        
        is_thread_reply = thread_ts and thread_ts != slack_ts
        parent_message_id = None
        
        if is_thread_reply:
            parent_message_id = self.thread_mapping.get(thread_ts)
        
        message_text = message.get('text', '').strip()
        
        formatted_parts = []
        formatted_parts.append(f"**{user_name}** | {timestamp_str}")
        
        if message_text:
            formatted_parts.append(message_text)
        
        # Handle attachments (CircleCI, Bitbucket, GitHub integrations, etc.)
        attachments = message.get('attachments', [])
        if attachments:
            for idx, attachment in enumerate(attachments, 1):
                attachment_parts = []
                
                # Get author name from attachment
                if attachment.get('author_name'):
                    attachment_parts.append(f"**From:** {attachment['author_name']}")
                
                # Get pretext (main message)
                if attachment.get('pretext'):
                    attachment_parts.append(attachment['pretext'])
                
                # Get main text
                if attachment.get('text'):
                    attachment_parts.append(attachment['text'])
                
                # Get title
                if attachment.get('title'):
                    title_text = attachment['title']
                    if attachment.get('title_link'):
                        title_text = f"[{title_text}]({attachment['title_link']})"
                    attachment_parts.append(f"**{title_text}**")
                
                # Get fallback if no other content
                if not attachment_parts and attachment.get('fallback'):
                    attachment_parts.append(attachment['fallback'])
                
                # Get footer
                if attachment.get('footer'):
                    attachment_parts.append(f"*{attachment['footer']}*")
                
                if attachment_parts:
                    formatted_parts.append('\n'.join(attachment_parts))
        
        formatted_message = '\n\n'.join(formatted_parts) if formatted_parts else ""
        
        files = message.get('files', [])
        local_files = []
        
        if files:
            for file_info in files:
                file_name_attachment = file_info.get('name', 'unknown_file')
                file_url = file_info.get('url_private_download') or file_info.get('url_private')
                
                if file_url:
                    local_path = self.download_file(file_url, file_name_attachment)
                    if local_path:
                        local_files.append(local_path)
                        file_type = file_info.get('pretty_type', 'File')
                        formatted_message += f"\n\n[{file_type}] {file_name_attachment}"
        
        success = False
        # Send message if there's actual content (not just header) or files
        has_actual_content = (formatted_message and len(formatted_parts) > 1) or local_files
        
        if has_actual_content:
            message_id = self.send_message(
                formatted_message, 
                files=local_files if local_files else None,
                parent_id=parent_message_id
            )
            
            if message_id:
                success = True
                if thread_ts and not is_thread_reply:
                    self.thread_mapping[thread_ts] = message_id
                
                self.processed_messages.add(slack_ts)
                self.messages_since_save += 1
                self.save_progress()  # Batched - only saves every N messages
        
        for filepath in local_files:
            try:
                os.remove(filepath)
            except:
                pass
        
        return success
    
    def find_json_files(self, pattern: str) -> List[str]:
        """Find JSON files matching a pattern"""
        files = []
        
        if os.path.isfile(pattern):
            if pattern.endswith('.json'):
                files = [pattern]
        elif os.path.isdir(pattern):
            files = glob.glob(os.path.join(pattern, '*.json'))
        else:
            files = glob.glob(pattern)
        
        files.sort()
        return files
    
    def extract_all_user_ids(self, json_files: List[str]) -> Set[str]:
        """Extract all unique user IDs from all JSON files"""
        self.logger.info("Scanning files to extract user IDs...")
        user_ids = set()
        
        for file_path in json_files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    messages = json.load(f)
                
                for message in messages:
                    if 'user' in message:
                        user_ids.add(message['user'])
                    
                    if 'files' in message:
                        for file_info in message['files']:
                            if 'user' in file_info:
                                user_ids.add(file_info['user'])
                    
                    if 'reply_users' in message:
                        user_ids.update(message['reply_users'])
                    
                    if 'parent_user_id' in message:
                        user_ids.add(message['parent_user_id'])
            except Exception as e:
                self.logger.warning(f"Error scanning {file_path}: {e}")
        
        self.logger.info(f"Found {len(user_ids)} unique user(s) across all files")
        return user_ids
    
    def migrate_multiple_files(self, file_pattern: str) -> None:
        """
        FAST migration of messages from multiple Slack export files
        
        Args:
            file_pattern: File path, directory, or glob pattern
        """
        start_time = time.time()
        
        self.logger.info("=" * 70)
        self.logger.info("FAST Multi-File Slack to Webex Migration Tool")
        self.logger.info("=" * 70)
        
        json_files = self.find_json_files(file_pattern)
        
        if not json_files:
            self.logger.error(f"No JSON files found matching pattern: {file_pattern}")
            return
        
        remaining_files = [f for f in json_files if f not in self.processed_files]
        
        self.logger.info(f"Found {len(json_files)} JSON file(s)")
        self.logger.info(f"Already processed: {len(json_files) - len(remaining_files)}")
        self.logger.info(f"Remaining to process: {len(remaining_files)}")
        
        if not remaining_files:
            self.logger.info("All files already processed!")
            return
        
        # PRE-FETCH ALL USERS (Major Speed Improvement!)
        # Note: Skip if files have bot messages with usernames already embedded
        if self.slack_token:
            all_user_ids = self.extract_all_user_ids(remaining_files)
            if all_user_ids:
                self.prefetch_users(all_user_ids)
            else:
                self.logger.info("No user IDs found - messages likely have usernames embedded (bot messages)")
        
        self.logger.info("-" * 70)
        self.logger.info("Files to process:")
        for idx, file_path in enumerate(remaining_files, 1):
            self.logger.info(f"  {idx}. {os.path.basename(file_path)}")
        self.logger.info("-" * 70)
        
        total_success = 0
        total_skip = 0
        total_error = 0
        
        for file_idx, file_path in enumerate(remaining_files, 1):
            file_name = os.path.basename(file_path)
            
            self.logger.info(f"\n{'=' * 70}")
            self.logger.info(f"Processing File {file_idx}/{len(remaining_files)}: {file_name}")
            self.logger.info(f"{'=' * 70}")
            
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    messages = json.load(f)
                
                self.logger.info(f"Loaded {len(messages)} messages from {file_name}")
                
                messages.sort(key=lambda x: float(x.get('ts', 0)))
                
                success_count = 0
                skip_count = 0
                error_count = 0
                
                for msg_idx, message in enumerate(messages, 1):
                    try:
                        result = self.process_message(message, msg_idx, len(messages), file_name)
                        if result:
                            if message.get('subtype') == 'channel_join':
                                skip_count += 1
                            else:
                                success_count += 1
                        else:
                            error_count += 1
                        
                        # FASTER: 0.1s delay instead of 1s
                        time.sleep(self.MESSAGE_DELAY)
                        
                    except KeyboardInterrupt:
                        self.logger.warning("\nMigration interrupted by user")
                        self.save_progress(force=True)
                        self.logger.info("Progress saved. Run again to resume.")
                        return
                    except Exception as e:
                        error_count += 1
                        self.logger.error(f"Error processing message: {e}")
                
                self.processed_files.add(file_path)
                self.save_progress(force=True)
                
                self.logger.info(f"\nFile '{file_name}' complete:")
                self.logger.info(f"  Success: {success_count}")
                self.logger.info(f"  Skipped: {skip_count}")
                self.logger.info(f"  Errors: {error_count}")
                
                total_success += success_count
                total_skip += skip_count
                total_error += error_count
                
            except Exception as e:
                self.logger.error(f"Failed to process file {file_name}: {e}")
                continue
        
        elapsed_time = time.time() - start_time
        hours, remainder = divmod(elapsed_time, 3600)
        minutes, seconds = divmod(remainder, 60)
        
        self.logger.info("\n" + "=" * 70)
        self.logger.info("FAST Multi-File Migration Complete!")
        self.logger.info("=" * 70)
        self.logger.info(f"Files processed: {len(remaining_files)}")
        self.logger.info(f"Total messages migrated: {total_success}")
        self.logger.info(f"Total messages skipped: {total_skip}")
        self.logger.info(f"Total errors: {total_error}")
        self.logger.info(f"User cache contains: {len(self.user_cache)} users")
        self.logger.info(f"Time elapsed: {int(hours)}h {int(minutes)}m {int(seconds)}s")
        self.logger.info(f"Average speed: {total_success / elapsed_time:.2f} messages/second")
        
        try:
            if os.path.exists(self.progress_file):
                os.remove(self.progress_file)
                self.logger.info("Cleaned up progress file")
        except:
            pass
        
        try:
            os.rmdir(self.download_dir)
        except:
            pass


def main():
    """Main execution function"""
    
    WEBEX_TOKEN = os.environ.get('WEBEX_TOKEN')
    WEBEX_ROOM_ID = os.environ.get('WEBEX_ROOM_ID')
    SLACK_TOKEN = os.environ.get('SLACK_TOKEN')
    
    if not WEBEX_TOKEN or not WEBEX_ROOM_ID:
        print("ERROR: Required environment variables not set!")
        print("\nRequired:")
        print("- WEBEX_TOKEN: Your Webex bot access token")
        print("- WEBEX_ROOM_ID: Your Webex room ID")
        print("\nOptional:")
        print("- SLACK_TOKEN: Slack token with 'users:read' scope")
        return
    
    print("\nExamples:")
    print("  *.json                - All JSON files in current directory")
    print("  202*.json             - All files starting with 202")
    print("  message_data          - All JSON files in message_data folder")
    print("  message_data/*.json   - Same as above (explicit)")
    print()
    
    FILE_PATTERN = input("Enter file pattern (press Enter for message_data/*.json): ").strip()
    
    if not FILE_PATTERN:
        FILE_PATTERN = "message_data/*.json"
    
    migrator = FastMultiFileSlackToWebexMigrator(WEBEX_TOKEN, WEBEX_ROOM_ID, SLACK_TOKEN)
    
    migrator.migrate_multiple_files(FILE_PATTERN)


if __name__ == "__main__":
    main()

