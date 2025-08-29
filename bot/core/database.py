import sqlite3
import logging
import secrets
import threading
from contextlib import contextmanager
from typing import Optional

from config import Config

logger = logging.getLogger(__name__)


class Database:
    def __init__(self, path: str):
        self.path = path
        self._lock = threading.Lock()
        self._init_connection()
        self.setup_database()

    def _init_connection(self) -> None:
        self._connection = sqlite3.connect(self.path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")

    @contextmanager
    def get_connection(self):
        with self._lock:
            try:
                yield self._connection
                self._connection.commit()
            except Exception as e:
                self._connection.rollback()
                logger.error(f"Database error: {str(e)}")
                raise

    def setup_database(self) -> None:
        with self.get_connection() as conn:
            cur = conn.cursor()

            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS profiles (
                    discord_id TEXT PRIMARY KEY,
                    discord_username TEXT NOT NULL,
                    name TEXT NOT NULL,
                    skills TEXT,
                    interests TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                '''
            )

            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS teams (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    code TEXT UNIQUE NOT NULL,
                    owner_id TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(owner_id) REFERENCES profiles(discord_id)
                )
                '''
            )

            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS team_members (
                    team_id INTEGER NOT NULL,
                    discord_id TEXT NOT NULL,
                    discord_username TEXT NOT NULL,
                    joined_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY(team_id) REFERENCES teams(id) ON DELETE CASCADE,
                    FOREIGN KEY(discord_id) REFERENCES profiles(discord_id),
                    PRIMARY KEY (team_id, discord_id)
                )
                '''
            )

            cur.execute('CREATE INDEX IF NOT EXISTS idx_teams_code ON teams(code)')
            cur.execute('CREATE INDEX IF NOT EXISTS idx_members_discord ON team_members(discord_id)')

            cur.execute(
                '''
                CREATE TRIGGER IF NOT EXISTS update_profile_timestamp
                AFTER UPDATE ON profiles
                BEGIN
                    UPDATE profiles SET updated_at = CURRENT_TIMESTAMP
                    WHERE discord_id = old.discord_id;
                END;
                '''
            )

            cur.execute(
                '''
                CREATE TABLE IF NOT EXISTS volunteer_tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    creator_id TEXT NOT NULL,
                    creator_username TEXT NOT NULL,
                    claimed_by TEXT,
                    claimed_by_username TEXT,
                    status TEXT NOT NULL DEFAULT 'open',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
                '''
            )

        logger.info("Database setup complete")

    # Profiles
    def upsert_profile(self, discord_id, discord_username, name, skills, interests):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                '''
                INSERT INTO profiles (
                    discord_id, discord_username, name, skills, interests
                ) VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(discord_id) DO UPDATE SET
                    discord_username = excluded.discord_username,
                    name = excluded.name,
                    skills = excluded.skills,
                    interests = excluded.interests
                ''',
                (discord_id, discord_username, name, skills, interests)
            )
            return cur.lastrowid

    def get_profile(self, discord_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute('SELECT * FROM profiles WHERE discord_id = ?', (discord_id,))
            return cur.fetchone()

    def search_profiles(self, skills=None, interests=None, limit=10):
        with self.get_connection() as conn:
            cur = conn.cursor()
            query = "SELECT * FROM profiles WHERE "
            conditions = []
            params = []

            if skills:
                skills_list = [f"%{skill.strip()}%" for skill in skills.split(",")]
                conditions.append(" OR ".join(["skills LIKE ?" for _ in skills_list]))
                params.extend(skills_list)

            if interests:
                interests_list = [f"%{interest.strip()}%" for interest in interests.split(",")]
                conditions.append(" OR ".join(["interests LIKE ?" for _ in interests_list]))
                params.extend(interests_list)

            if not conditions:
                return []

            query += " AND ".join([f"({c})" for c in conditions])
            query += " ORDER BY updated_at DESC LIMIT ?"
            params.append(limit)

            cur.execute(query, params)
            return cur.fetchall()

    # Teams
    def create_team(self, name, owner_id, owner_username):
        with self.get_connection() as conn:
            cur = conn.cursor()
            code = secrets.token_hex(4).upper()
            try:
                cur.execute(
                    "INSERT INTO teams (name, code, owner_id) VALUES (?, ?, ?)",
                    (name, code, owner_id)
                )
                team_id = cur.lastrowid

                cur.execute(
                    "INSERT INTO team_members (team_id, discord_id, discord_username) VALUES (?, ?, ?)",
                    (team_id, owner_id, owner_username)
                )
                return team_id, code
            except sqlite3.IntegrityError:
                return self.create_team(name, owner_id, owner_username)

    def add_team_member(self, team_id, discord_id, discord_username):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO team_members (team_id, discord_id, discord_username) VALUES (?, ?, ?)",
                (team_id, discord_id, discord_username)
            )

    def remove_team_member(self, discord_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM team_members WHERE discord_id = ?", (discord_id,))
            return cur.rowcount > 0

    def get_team_by_code(self, code):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM teams WHERE code = ?", (code,))
            return cur.fetchone()

    def get_team_by_member(self, discord_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                '''
                SELECT t.*, tm.joined_at
                FROM teams t
                JOIN team_members tm ON t.id = tm.team_id
                WHERE tm.discord_id = ?
                ''',
                (discord_id,)
            )
            return cur.fetchone()

    def get_team_members(self, team_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM team_members WHERE team_id = ? ORDER BY joined_at", (team_id,))
            return cur.fetchall()

    def delete_team_if_empty(self, team_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM team_members WHERE team_id = ?", (team_id,))
            count = cur.fetchone()[0]
            if count == 0:
                cur.execute("DELETE FROM teams WHERE id = ?", (team_id,))
                return True
            return False

    def delete_team(self, team_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM team_members WHERE team_id = ?", (team_id,))
            cur.execute("DELETE FROM teams WHERE id = ?", (team_id,))

    def transfer_team_ownership(self, team_id, new_owner_id):
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("UPDATE teams SET owner_id = ? WHERE id = ?", (new_owner_id, team_id))

    # Volunteer tasks
    def create_volunteer_task(self, title: str, creator_id: str, creator_username: str) -> int:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute(
                '''
                INSERT INTO volunteer_tasks (title, creator_id, creator_username)
                VALUES (?, ?, ?)
                ''',
                (title, creator_id, creator_username)
            )
            return cur.lastrowid

    def get_all_volunteer_tasks(self) -> list[sqlite3.Row]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM volunteer_tasks ORDER BY status ASC, created_at DESC")
            return cur.fetchall()

    def get_volunteer_task_by_id(self, task_id: int) -> Optional[sqlite3.Row]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM volunteer_tasks WHERE id = ?", (task_id,))
            return cur.fetchone()

    def join_volunteer_task(self, task_id: int, user_id: str, username: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT status FROM volunteer_tasks WHERE id = ?", (task_id,))
            row = cur.fetchone()
            if not row or row["status"] != "open":
                return False
            cur.execute(
                '''
                UPDATE volunteer_tasks
                SET claimed_by = ?, claimed_by_username = ?, status = 'claimed', updated_at = CURRENT_TIMESTAMP
                WHERE id = ? AND status = 'open'
                ''',
                (user_id, username, task_id)
            )
            return cur.rowcount > 0

    def leave_volunteer_task(self, task_id: int, user_id: str) -> bool:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT claimed_by FROM volunteer_tasks WHERE id = ?", (task_id,))
            row = cur.fetchone()
            if not row or row["claimed_by"] != str(user_id):
                return False
            cur.execute(
                '''
                UPDATE volunteer_tasks
                SET claimed_by = NULL, claimed_by_username = NULL, status = 'open', updated_at = CURRENT_TIMESTAMP
                WHERE id = ?
                ''',
                (task_id,)
            )
            return cur.rowcount > 0

    def remove_volunteer_task(self, task_id: int) -> bool:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM volunteer_tasks WHERE id = ?", (task_id,))
            return cur.rowcount > 0

    def get_user_volunteer_status(self, user_id: str) -> dict[str, list[sqlite3.Row]]:
        with self.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT * FROM volunteer_tasks WHERE creator_id = ? ORDER BY created_at DESC", (user_id,))
            created = cur.fetchall()
            cur.execute("SELECT * FROM volunteer_tasks WHERE claimed_by = ? ORDER BY updated_at DESC", (user_id,))
            joined = cur.fetchall()
            return {"created": created, "joined": joined}


db = Database(Config.DATABASE_PATH)

__all__ = ["db", "Database"]
