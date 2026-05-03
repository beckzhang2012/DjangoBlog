from django.core.management.base import BaseCommand
from django.utils import timezone

from blog.models import Article


class Command(BaseCommand):
    help = 'Publish all scheduled articles that have reached their publication time'

    def handle(self, *args, **options):
        now = timezone.now()
        scheduled_articles = Article.objects.filter(status='s', pub_time__lte=now)
        count = scheduled_articles.count()
        
        if count > 0:
            updated = scheduled_articles.update(status='p')
            self.stdout.write(
                self.style.SUCCESS(
                    'Successfully published {} scheduled article(s)'.format(updated)
                )
            )
        else:
            self.stdout.write(
                self.style.SUCCESS('No scheduled articles to publish')
            )