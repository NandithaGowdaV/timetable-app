from django.db import models
from django.contrib.auth.models import User

class Slot(models.Model):
    day = models.CharField(max_length=10)
    time = models.CharField(max_length=20)
    subject = models.CharField(max_length=100, blank=True)
    teacher = models.ForeignKey('Teacher', on_delete=models.SET_NULL, null=True, blank=True)

    def __str__(self):
        return f"{self.day} {self.time} - {self.subject or 'Free'}"

class Teacher(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    preferred_slots = models.ManyToManyField(Slot, blank=True)

    def __str__(self):
        return self.user.username

class Student(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)

    def __str__(self):
        return self.user.username
