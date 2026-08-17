from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required, user_passes_test
from .models import Slot, Teacher
from django.contrib.auth.models import User
import random

def is_admin(user):
    return user.is_superuser

def is_teacher(user):
    return hasattr(user, 'teacher')

def is_student(user):
    return hasattr(user, 'student')

@login_required
@user_passes_test(is_admin)
def generate_timetable(request):
    Slot.objects.all().delete()

    days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri']
    times = ['9-10', '10-11', '11-12', '1-2', '2-3']
    teachers = list(Teacher.objects.all())

    for day in days:
        for time in times:
            slot = Slot(day=day, time=time)
            if teachers:
                teacher = random.choice(teachers)
                slot.teacher = teacher
                slot.subject = "AutoSub"
            slot.save()

    return redirect('view_timetable')

@login_required
@user_passes_test(is_teacher)
def select_slots(request):
    teacher = request.user.teacher
    slots = Slot.objects.all()

    if request.method == 'POST':
        selected = request.POST.getlist('slot_ids')
        teacher.preferred_slots.set(selected)
        return redirect('view_timetable')

    return render(request, 'timetable/select_slots.html', {'slots': slots})

@login_required
def view_timetable(request):
    slots = Slot.objects.all().order_by('day', 'time')
    return render(request, 'timetable/view_timetable.html', {'slots': slots})
