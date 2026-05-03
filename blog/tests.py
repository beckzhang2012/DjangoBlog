import os

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.paginator import Paginator
from django.templatetags.static import static
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import BlogUser
from blog.forms import BlogSearchForm
from blog.models import Article, Category, Tag, SideBar, Links
from blog.templatetags.blog_tags import load_pagination_info, load_articletags
from djangoblog.utils import get_current_site, get_sha256
from oauth.models import OAuthUser, OAuthConfig


# Create your tests here.

class ArticleTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.factory = RequestFactory()

    def test_validate_article(self):
        site = get_current_site().domain
        user = BlogUser.objects.get_or_create(
            email="liangliangyy@gmail.com",
            username="liangliangyy")[0]
        user.set_password("liangliangyy")
        user.is_staff = True
        user.is_superuser = True
        user.save()
        response = self.client.get(user.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        response = self.client.get('/admin/servermanager/emailsendlog/')
        response = self.client.get('admin/admin/logentry/')
        s = SideBar()
        s.sequence = 1
        s.name = 'test'
        s.content = 'test content'
        s.is_enable = True
        s.save()

        category = Category()
        category.name = "category"
        category.creation_time = timezone.now()
        category.last_mod_time = timezone.now()
        category.save()

        tag = Tag()
        tag.name = "nicetag"
        tag.save()

        article = Article()
        article.title = "nicetitle"
        article.body = "nicecontent"
        article.author = user
        article.category = category
        article.type = 'a'
        article.status = 'p'

        article.save()
        self.assertEqual(0, article.tags.count())
        article.tags.add(tag)
        article.save()
        self.assertEqual(1, article.tags.count())

        for i in range(20):
            article = Article()
            article.title = "nicetitle" + str(i)
            article.body = "nicetitle" + str(i)
            article.author = user
            article.category = category
            article.type = 'a'
            article.status = 'p'
            article.save()
            article.tags.add(tag)
            article.save()
        from blog.documents import ELASTICSEARCH_ENABLED
        if ELASTICSEARCH_ENABLED:
            call_command("build_index")
            response = self.client.get('/search', {'q': 'nicetitle'})
            self.assertEqual(response.status_code, 200)

        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        from djangoblog.spider_notify import SpiderNotify
        SpiderNotify.notify(article.get_absolute_url())
        response = self.client.get(tag.get_absolute_url())
        self.assertEqual(response.status_code, 200)

        response = self.client.get(category.get_absolute_url())
        self.assertEqual(response.status_code, 200)

        response = self.client.get('/search', {'q': 'django'})
        self.assertEqual(response.status_code, 200)
        s = load_articletags(article)
        self.assertIsNotNone(s)

        self.client.login(username='liangliangyy', password='liangliangyy')

        response = self.client.get(reverse('blog:archives'))
        self.assertEqual(response.status_code, 200)

        p = Paginator(Article.objects.all(), settings.PAGINATE_BY)
        self.check_pagination(p, '', '')

        p = Paginator(Article.objects.filter(tags=tag), settings.PAGINATE_BY)
        self.check_pagination(p, '分类标签归档', tag.slug)

        p = Paginator(
            Article.objects.filter(
                author__username='liangliangyy'), settings.PAGINATE_BY)
        self.check_pagination(p, '作者文章归档', 'liangliangyy')

        p = Paginator(Article.objects.filter(category=category), settings.PAGINATE_BY)
        self.check_pagination(p, '分类目录归档', category.slug)

        f = BlogSearchForm()
        f.search()
        # self.client.login(username='liangliangyy', password='liangliangyy')
        from djangoblog.spider_notify import SpiderNotify
        SpiderNotify.baidu_notify([article.get_full_url()])

        from blog.templatetags.blog_tags import gravatar_url, gravatar
        u = gravatar_url('liangliangyy@gmail.com')
        u = gravatar('liangliangyy@gmail.com')

        link = Links(
            sequence=1,
            name="lylinux",
            link='https://wwww.lylinux.net')
        link.save()
        response = self.client.get('/links.html')
        self.assertEqual(response.status_code, 200)

        response = self.client.get('/feed/')
        self.assertEqual(response.status_code, 200)

        response = self.client.get('/sitemap.xml')
        self.assertEqual(response.status_code, 200)

        self.client.get("/admin/blog/article/1/delete/")
        self.client.get('/admin/servermanager/emailsendlog/')
        self.client.get('/admin/admin/logentry/')
        self.client.get('/admin/admin/logentry/1/change/')

    def check_pagination(self, p, type, value):
        for page in range(1, p.num_pages + 1):
            s = load_pagination_info(p.page(page), type, value)
            self.assertIsNotNone(s)
            if s['previous_url']:
                response = self.client.get(s['previous_url'])
                self.assertEqual(response.status_code, 200)
            if s['next_url']:
                response = self.client.get(s['next_url'])
                self.assertEqual(response.status_code, 200)

    def test_image(self):
        import requests
        rsp = requests.get(
            'https://www.python.org/static/img/python-logo.png')
        imagepath = os.path.join(settings.BASE_DIR, 'python.png')
        with open(imagepath, 'wb') as file:
            file.write(rsp.content)
        rsp = self.client.post('/upload')
        self.assertEqual(rsp.status_code, 403)
        sign = get_sha256(get_sha256(settings.SECRET_KEY))
        with open(imagepath, 'rb') as file:
            imgfile = SimpleUploadedFile(
                'python.png', file.read(), content_type='image/jpg')
            form_data = {'python.png': imgfile}
            rsp = self.client.post(
                '/upload?sign=' + sign, form_data, follow=True)
            self.assertEqual(rsp.status_code, 200)
        os.remove(imagepath)
        from djangoblog.utils import save_user_avatar, send_email
        send_email(['qq@qq.com'], 'testTitle', 'testContent')
        save_user_avatar(
            'https://www.python.org/static/img/python-logo.png')

    def test_errorpage(self):
        rsp = self.client.get('/eee')
        self.assertEqual(rsp.status_code, 404)

    def test_commands(self):
        user = BlogUser.objects.get_or_create(
            email="liangliangyy@gmail.com",
            username="liangliangyy")[0]
        user.set_password("liangliangyy")
        user.is_staff = True
        user.is_superuser = True
        user.save()

        c = OAuthConfig()
        c.type = 'qq'
        c.appkey = 'appkey'
        c.appsecret = 'appsecret'
        c.save()

        u = OAuthUser()
        u.type = 'qq'
        u.openid = 'openid'
        u.user = user
        u.picture = static("/blog/img/avatar.png")
        u.metadata = '''
{
"figureurl": "https://qzapp.qlogo.cn/qzapp/101513904/C740E30B4113EAA80E0D9918ABC78E82/30"
}'''
        u.save()

        u = OAuthUser()
        u.type = 'qq'
        u.openid = 'openid1'
        u.picture = 'https://qzapp.qlogo.cn/qzapp/101513904/C740E30B4113EAA80E0D9918ABC78E82/30'
        u.metadata = '''
        {
       "figureurl": "https://qzapp.qlogo.cn/qzapp/101513904/C740E30B4113EAA80E0D9918ABC78E82/30"
        }'''
        u.save()

        from blog.documents import ELASTICSEARCH_ENABLED
        if ELASTICSEARCH_ENABLED:
            call_command("build_index")
        call_command("ping_baidu", "all")
        call_command("create_testdata")
        call_command("clear_cache")
        call_command("sync_user_avatar")
        call_command("build_search_words")


class ScheduledArticleTest(TestCase):
    def setUp(self):
        self.client = Client()
        
        self.author = BlogUser.objects.create_superuser(
            email="author@test.com",
            username="testauthor",
            password="testpass123"
        )
        
        self.other_user = BlogUser.objects.create_superuser(
            email="other@test.com",
            username="otheruser",
            password="testpass123"
        )
        
        self.category = Category.objects.create(name="TestCategory")
        
    def create_article(self, status, pub_time=None):
        article = Article()
        article.title = "Scheduled Test Article - {}".format(timezone.now())
        article.body = "Test content"
        article.author = self.author
        article.category = self.category
        article.type = 'a'
        article.status = status
        if pub_time:
            article.pub_time = pub_time
        article.save()
        return article
    
    def test_anonymous_user_cannot_see_scheduled_article(self):
        article = self.create_article(status='s')
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 404)
    
    def test_other_user_cannot_see_scheduled_article(self):
        article = self.create_article(status='s')
        self.client.login(username='otheruser', password='testpass123')
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 404)
    
    def test_author_can_see_scheduled_article(self):
        article = self.create_article(status='s')
        self.client.login(username='testauthor', password='testpass123')
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Scheduled - Not Published')
    
    def test_superuser_can_see_others_scheduled_article(self):
        article = self.create_article(status='s')
        other_superuser = BlogUser.objects.create_superuser(
            email="admin2@test.com",
            username="admin2",
            password="testpass123"
        )
        self.client.login(username='admin2', password='testpass123')
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
    
    def test_publish_scheduled_command_only_publishes_due_articles(self):
        past_time = timezone.now() - timezone.timedelta(hours=1)
        future_time = timezone.now() + timezone.timedelta(hours=1)
        
        due_article = self.create_article(status='s', pub_time=past_time)
        future_article = self.create_article(status='s', pub_time=future_time)
        
        self.assertEqual(Article.objects.filter(status='s').count(), 2)
        
        call_command('publish_scheduled')
        
        due_article.refresh_from_db()
        future_article.refresh_from_db()
        
        self.assertEqual(due_article.status, 'p')
        self.assertEqual(future_article.status, 's')
        self.assertEqual(Article.objects.filter(status='s').count(), 1)
    
    def test_draft_article_visibility(self):
        article = self.create_article(status='d')
        
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 404)
        
        self.client.login(username='testauthor', password='testpass123')
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
    
    def test_published_article_visible_to_all(self):
        article = self.create_article(status='p')
        
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        
        self.client.login(username='otheruser', password='testpass123')
        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
    
    def test_cannot_change_published_to_scheduled_directly(self):
        from django.core.exceptions import ValidationError
        
        article = self.create_article(status='p')
        article.status = 's'
        
        with self.assertRaises(ValidationError):
            article.save()
        
        article.refresh_from_db()
        self.assertEqual(article.status, 'p')
    
    def test_valid_status_transitions(self):
        from django.core.exceptions import ValidationError
        
        article = self.create_article(status='d')
        
        article.status = 's'
        article.save()
        article.refresh_from_db()
        self.assertEqual(article.status, 's')
        
        article.status = 'd'
        article.save()
        article.refresh_from_db()
        self.assertEqual(article.status, 'd')
        
        article.status = 's'
        article.save()
        article.status = 'p'
        article.save()
        article.refresh_from_db()
        self.assertEqual(article.status, 'p')
        
        article.status = 'd'
        article.save()
        article.refresh_from_db()
        self.assertEqual(article.status, 'd')
