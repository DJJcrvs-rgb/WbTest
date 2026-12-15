"""
预置 Skills 自动初始化命令

每次部署时自动将 bundled_skills 目录中的 Skill 同步到系统。
- 新 Skill：创建数据库记录并复制文件
- 已有 Skill：更新内容和文件（保留用户的 is_active 设置）
"""

import os
import shutil
import logging

from django.conf import settings
from django.core.management.base import BaseCommand
from django.contrib.auth import get_user_model

logger = logging.getLogger(__name__)
User = get_user_model()

EXCLUDE_PATTERNS = {
    '.venv', 'venv', '__pycache__', 'node_modules', '.git',
    '.mypy_cache', '.pytest_cache', '.DS_Store', 'Thumbs.db',
}


def _sync_files(src_dir: str, dst_dir: str):
    """将源目录文件同步到目标目录（覆盖更新，不删除目标中的运行时产物）"""
    os.makedirs(dst_dir, exist_ok=True)

    for item in os.listdir(src_dir):
        # 跳过虚拟环境、缓存和依赖目录，避免把运行时垃圾同步进媒体目录。
        if item in EXCLUDE_PATTERNS:
            continue
        src = os.path.join(src_dir, item)
        dst = os.path.join(dst_dir, item)
        if os.path.isdir(src):
            shutil.copytree(
                src, dst, dirs_exist_ok=True,
                ignore=shutil.ignore_patterns(*EXCLUDE_PATTERNS),
            )
        else:
            shutil.copy2(src, dst)


def _find_skill_dirs(root_dir: str) -> list[str]:
    """递归查找所有包含 SKILL.md 的目录（找到后不再深入其子目录）。

    预置包中存在嵌套结构（如 draw-skill/drawio/SKILL.md），仅扫描一级目录会漏掉，
    因此与 Skill.create_from_zip 的发现逻辑保持一致。
    """
    found = []
    for current, dirs, files in os.walk(root_dir):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_PATTERNS]
        if 'SKILL.md' in files:
            found.append(current)
            dirs.clear()
    return sorted(found)


class Command(BaseCommand):
    help = '从 bundled_skills 目录同步预置 Skills（新增或更新）'

    @staticmethod
    def _resolve_api_key() -> str:
        """解析可注入内部 Skill 的 API Key：环境变量优先，其次库内有效 Key。"""
        env_key = (os.environ.get('WHARTTEST_API_KEY') or '').strip()
        if env_key:
            return env_key
        try:
            from api_keys.models import APIKey
            for row in APIKey.objects.filter(is_active=True).order_by('id'):
                if row.is_valid():
                    return row.key
        except Exception:
            pass
        return ''

    @staticmethod
    def _inject_api_key(skill_dir: str, skill_name: str, api_key: str) -> None:
        """对内部平台 Skill 注入 API Key 到已落盘脚本（非内部 Skill 直接跳过）。"""
        if not api_key:
            return
        try:
            from skills.platform_skills import inject_api_key_into_skill_dir, is_internal_platform_skill
            if is_internal_platform_skill(skill_name):
                inject_api_key_into_skill_dir(skill_dir, skill_name, api_key)
        except Exception as exc:
            logger.warning('注入 API Key 失败 skill=%s: %s', skill_name, exc)

    def add_arguments(self, parser):
        # 支持通过参数或环境变量指定预置 Skills 目录。
        parser.add_argument(
            '--skills-dir',
            default=os.environ.get('BUNDLED_SKILLS_DIR', '/app/bundled_skills'),
            help='预置 Skills 目录路径（默认 /app/bundled_skills）',
        )

    def handle(self, *args, **options):
        skills_dir = options['skills_dir']

        # 条件：目录不存在；动作：告警并退出；结果：部署环境可无 bundled_skills 也不中断启动流程。
        if not os.path.isdir(skills_dir):
            self.stdout.write(self.style.WARNING(
                f'预置 Skills 目录不存在: {skills_dir}，跳过初始化'
            ))
            return

        from skills.models import Skill
        from projects.models import Project

        admin_user = User.objects.filter(is_superuser=True).order_by('id').first()
        # 条件：无管理员用户；动作：跳过导入；结果：避免创建“无归属”Skill 记录。
        if not admin_user:
            self.stdout.write(self.style.WARNING('未找到管理员用户，跳过 Skills 初始化'))
            return

        project = Project.objects.order_by('id').first()
        # 条件：系统尚无项目；动作：创建默认项目；结果：预置 Skill 有合法项目归属。
        if not project:
            project = Project.objects.create(
                name='默认项目',
                description='系统自动创建的默认项目',
                owner=admin_user,
            )
            self.stdout.write(self.style.SUCCESS(f'创建默认项目: {project.name}'))

        # 内部平台 Skill 依赖 API Key 调用后端，准备好可注入的 Key（取不到则留空，不阻断其它 Skill）。
        api_key = self._resolve_api_key()

        created_count = 0
        updated_count = 0

        for entry_path in _find_skill_dirs(skills_dir):
            entry = os.path.basename(os.path.normpath(entry_path))

            skill_md_path = os.path.join(entry_path, 'SKILL.md')
            if not os.path.exists(skill_md_path):
                self.stdout.write(self.style.WARNING(f'  跳过 {entry}（无 SKILL.md）'))
                continue

            try:
                with open(skill_md_path, 'r', encoding='utf-8') as f:
                    skill_content = f.read()

                parsed = Skill.parse_skill_md(skill_content)
                skill_name = parsed['name']

                existing = Skill.objects.filter(name=skill_name).first()

                if existing:
                    # 条件：Skill 已存在；动作：更新内容和文件；结果：保留 is_active 等用户运行态配置。
                    existing.description = parsed['description']
                    existing.skill_content = skill_content
                    existing.save(update_fields=['description', 'skill_content', 'updated_at'])

                    full_path = existing.get_full_path()
                    if full_path:
                        _sync_files(entry_path, full_path)
                        self._inject_api_key(full_path, skill_name, api_key)

                    self.stdout.write(f'  更新 {skill_name}')
                    updated_count += 1
                else:
                    # 条件：Skill 不存在；动作：创建记录并同步文件；结果：新增预置 Skill 生效。
                    skill = Skill.objects.create(
                        project=project,
                        creator=admin_user,
                        name=skill_name,
                        description=parsed['description'],
                        skill_content=skill_content,
                        is_active=True,
                    )

                    storage_path = f'skills/{project.id}/{skill.id}'
                    full_path = os.path.join(settings.MEDIA_ROOT, storage_path)
                    _sync_files(entry_path, full_path)
                    self._inject_api_key(full_path, skill_name, api_key)

                    skill.skill_path = storage_path
                    skill.save(update_fields=['skill_path'])

                    self.stdout.write(self.style.SUCCESS(f'  导入 {skill_name}'))
                    created_count += 1

            except Exception as e:
                # 单个 Skill 导入失败不影响后续条目，记录异常后继续处理。
                self.stdout.write(self.style.ERROR(f'  {entry} 失败: {e}'))
                logger.exception('同步 Skill %s 失败', entry)

        self.stdout.write(self.style.SUCCESS(
            f'Skills 同步完成: 新增 {created_count}，更新 {updated_count}'
        ))
