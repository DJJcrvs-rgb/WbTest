"""为指定用户（默认第一个超级用户）灌入全部默认提示词。

历史问题：本命令原先只硬编码了「测试用例执行」一条提示词，导致新部署/新用户
在「需求评审」时因缺少完整性/一致性/可测性/可行性/清晰度/逻辑 6 个专项提示词
而报「所有专项分析均失败」。现改为直接复用 prompts.services.initialize_user_prompts，
与前端「提示词管理 → 初始化提示词」按钮行为完全一致。
"""

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from prompts.services import initialize_user_prompts


class Command(BaseCommand):
    help = 'Initializes the database with default prompts for the system.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--user',
            type=int,
            help='User ID to assign the prompts to (default: first superuser)',
        )
        parser.add_argument(
            '--all-users',
            action='store_true',
            help='Initialize default prompts for every user in the system',
        )
        parser.add_argument(
            '--force',
            action='store_true',
            help='Overwrite prompts that already exist (default: skip them)',
        )
        parser.add_argument(
            '--language',
            default='zh',
            choices=['zh', 'en'],
            help='Prompt language (default: zh)',
        )

    def handle(self, *args, **options):
        target_users = []

        if options.get('all_users'):
            target_users = list(User.objects.all())
            if not target_users:
                self.stdout.write(self.style.ERROR('No users found in the system.'))
                return
        else:
            user_id = options.get('user')
            if user_id:
                user = User.objects.filter(id=user_id).first()
                if not user:
                    self.stdout.write(
                        self.style.ERROR(f'User with ID {user_id} not found')
                    )
                    return
            else:
                user = User.objects.filter(is_superuser=True).order_by('id').first()
                if not user:
                    self.stdout.write(
                        self.style.ERROR(
                            'No superuser found. Please create a superuser first '
                            'or specify a user ID.'
                        )
                    )
                    return
            target_users = [user]

        total_created = 0
        total_skipped = 0

        for user in target_users:
            self.stdout.write(f'Initializing prompts for user: {user.username} (ID: {user.id})')
            result = initialize_user_prompts(
                user,
                force_update=options.get('force', False),
                language=options.get('language', 'zh'),
            )
            summary = result.get('summary', {})
            created = summary.get('created_count', 0)
            skipped = summary.get('skipped_count', 0)
            total_created += created
            total_skipped += skipped

            self.stdout.write(
                self.style.SUCCESS(f'  created={created} skipped={skipped}')
            )
            for item in result.get('created', []):
                self.stdout.write(f'    + {item["name"]} ({item["prompt_type"]})')

        self.stdout.write(
            self.style.SUCCESS(
                f'Default prompts initialization complete. '
                f'created={total_created} skipped={total_skipped} '
                f'users={len(target_users)}'
            )
        )
