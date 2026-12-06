from django.db import models
from django.contrib.auth.models import User
# Create your models here.

# user 흥미
class UserInterest(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='interests') # user가 삭제되면 같이 삭제
    theme_name = models.CharField(max_length=50) # 관심 분야
    selected_at = models.DateTimeField(auto_now_add=True) # 최초 생성 시각만 기록

    class Meta:
        unique_together = ('user', 'theme_name')

    def __str__(self):
        return  f"{self.user.username} - {self.theme_name}"

class UserClickLog(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='click_logs')
    theme_name = models.CharField(max_length=50)
    click_count = models.PositiveIntegerField(default=0)
    last_clicked_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('user', 'theme_name')
    
    def __str__(self):
        return f"{self.user.username} - {self.theme_name} ({self.click_count}회)"