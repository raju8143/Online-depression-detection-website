from django.shortcuts import render
from django.template import RequestContext
from django.contrib import messages
import pymysql
from django.http import HttpResponse
from django.conf import settings
from django.core.files.storage import FileSystemStorage
import datetime
import os

import joblib
try:
    from PIL import Image
except ImportError:
    Image = None
try:
    import pytesseract
except ImportError:
    pytesseract = None
try:
    import matplotlib.pyplot as plt
except ImportError:
    plt = None
import re
try:
    import numpy as np
except ImportError:
    np = None
try:
    import speech_recognition as sr
except ImportError:
    sr = None
# Create your views here.

svm_classifier = joblib.load('svmClassifier.pkl')


def get_db_connection():
    db_config = settings.DATABASES.get('default', {})
    connection = pymysql.connect(
        host=db_config.get('HOST', '127.0.0.1'),
        port=int(db_config.get('PORT', 3306)),
        user=db_config.get('USER', 'root'),
        password=db_config.get('PASSWORD', ''),
        database=db_config.get('NAME', 'depression'),
        charset='utf8',
        autocommit=db_config.get('OPTIONS', {}).get('autocommit', True)
    )
    cursor = connection.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            username VARCHAR(100) PRIMARY KEY,
            password VARCHAR(100),
            contact_no VARCHAR(20),
            email VARCHAR(100),
            address VARCHAR(255)
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS postdata (
            username VARCHAR(100),
            post_data TEXT,
            post_time VARCHAR(100),
            depression VARCHAR(50),
            motivate_post VARCHAR(100)
        )
    """)
    connection.commit()
    return connection


def get_session_file_path():
    return os.path.join(settings.BASE_DIR, 'session.txt')


def get_logged_in_user():
    session_path = get_session_file_path()
    if os.path.exists(session_path):
        with open(session_path, 'r') as file:
            return file.read().strip()
    return ''


def update_pending_motivation(username, text):
    connection = get_db_connection()
    with connection:
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE postdata SET motivate_post=%s WHERE username=%s AND motivate_post='Pending' ORDER BY post_time DESC LIMIT 1",
            (text, username)
        )
        connection.commit()
        return cursor.rowcount


def index(request):
    if request.method == 'GET':
       return render(request, 'index.html', {})

def UploadPost(request):
    if request.method == 'GET':
       return render(request, 'UploadPost.html', {})

def Register(request):
    if request.method == 'GET':
       return render(request, 'Register.html', {})

def Admin(request):
    if request.method == 'GET':
       return render(request, 'Admin.html', {})

def Login(request):
    if request.method == 'GET':
       return render(request, 'Login.html', {})

def SendMotivatedPost(request):
    if request.method == 'GET':
       return render(request, 'SendMotivatedPost.html', {})


def predict(textdata,classifier):
   text_processed = textdata
   X =  [text_processed]
   sentiment = classifier.predict(X)
   return (sentiment[0])


def predictSentiment(textdata):
    result = predict(textdata, svm_classifier)
    predicts = ""
    if result == 0:
      predicts = "Negative"
    if result == 1:
      predicts = "Positive"
    return predicts

def SendMotivatedPostData(request):
     if request.method == 'POST':
        username = request.POST.get('t1', False)
        time = request.POST.get('t2', False) 
        text = request.POST.get('t3', False) 
        updated_count = update_pending_motivation(username, text)
        if updated_count >= 1:
            context= {'data':'Your motivated text sent to user '+username}
        else:
            context= {'data':'No pending post found for user '+username}
        return render(request, 'SendMotivatedPost.html', context)
        
def UploadPostData(request):
     if request.method == 'POST' and request.FILES.get('t1'):
        output = ''
        audio = None
        recognizer = None
        myfile = request.FILES['t1']
        fs = FileSystemStorage()
        name = str(myfile)
        if name.lower().endswith(('.txt')):
           name = 'text.txt'
        elif name.lower().endswith(('.png', '.jpg', '.jpeg', 'gif')):
           name = 'img.jpg'
        filename = fs.save(name, myfile)
        if name.lower().endswith(('.txt')):
           with open("text.txt", "r") as file:
              for line in file:
                 line = line.strip('\n')
                 output += line + ' '
        elif name.lower().endswith(('.png', '.jpg', '.jpeg', 'gif')):
           if Image is not None:
               output = pytesseract.image_to_string(Image.open(name))
               output = output.replace('\n',' ')
           else:
               output = ''
        elif name.lower().endswith(('.wav')):
           recognizer = sr.Recognizer()
           with sr.AudioFile(name) as source:
              audio = recognizer.record(source)
        if audio is not None and recognizer is not None:
           try:
              output = recognizer.recognize_google(audio)
           except Exception:
              pass
        user = get_logged_in_user()
        now = datetime.datetime.now()
        option = 'Pending'
        output = re.sub(r'\W+',' ', output)
        current_time = now.strftime("%Y-%m-%d %H:%M:%S")
        sentiment = predictSentiment(output.lower())
        db_connection = get_db_connection()
        db_cursor = db_connection.cursor()
        student_sql_query = "INSERT INTO postdata(username,post_data,post_time,depression,motivate_post) VALUES('"+user+"','"+output+"','"+current_time+"','"+sentiment+"','"+option+"')"
        db_cursor.execute(student_sql_query)
        db_connection.commit()
        print(db_cursor.rowcount, "Record Inserted")
        if db_cursor.rowcount == 1:
           context= {'data':'Detected Depression From Uploaded File : '+sentiment}
           return render(request, 'UploadPost.html', context)
        else:
           context= {'data':'Error in signup process'}
           return render(request, 'UploadPost.html', context)
        

def ViewUsers(request):
    if request.method == 'GET':
       strdata = '<table border=1 align=center width=100%><tr><th>Username</th><th>Password</th><th>Contact No</th><th>Email ID</th><th>Address</th></tr><tr>'
       con = get_db_connection()
       with con:
          cur = con.cursor()
          cur.execute("select * FROM users")
          rows = cur.fetchall()
          for row in rows: 
             strdata+='<td>'+row[0]+'</td><td>'+row[1]+'</td><td>'+row[2]+'</td><td>'+str(row[3])+'</td><td>'+str(row[4])+'</td></tr>'
    context= {'data':strdata}
    return render(request, 'ViewUsers.html', context)

def ViewPosts(request):
    if request.method == 'GET':
       positive = 0
       negative = 0        
       strdata = '<table border=1 align=center width=100%><tr><th>Username</th><th>Post Data</th><th>Post Time</th><th>Depression</th><th>Motivated Post</th></tr><tr>'
       con = get_db_connection()
       with con:
          cur = con.cursor()
          cur.execute("select * FROM postdata")
          rows = cur.fetchall()
          for row in rows: 
             if row[3] == 'Negative':
                negative = negative + 1
             else:
                positive = positive + 1
             strdata+='<td>'+row[0]+'</td><td>'+row[1]+'</td><td>'+str(row[2])+'</td><td>'+str(row[3])+'</td><td>'+str(row[4])+'</td></tr>'
    height = [positive,negative]
    bars = ('Depression Posts', 'Non Depression Post')
    y_pos = np.arange(len(bars))
    plt.bar(y_pos, height)
    plt.xticks(y_pos, bars)
    plt.show()   
    context= {'data':strdata}
    return render(request, 'ViewPosts.html', context)

def MotivatedText(request):
    if request.method == 'GET':
       user = get_logged_in_user()
       strdata = '<table border=1 align=center width=100%><tr><th>Username</th><th>Post Data</th><th>Post Time</th><th>Depression</th><th>Motivated Post</th></tr><tr>'
       con = get_db_connection()
       with con:
          cur = con.cursor()
          cur.execute("select * FROM postdata where username=%s order by post_time desc", (user,))
          rows = cur.fetchall()
          if not rows:
              strdata = '<p align=center>No posts found for this user.</p>'
          else:
              for row in rows: 
                  strdata+='<td>'+row[0]+'</td><td>'+row[1]+'</td><td>'+str(row[2])+'</td><td>'+str(row[3])+'</td><td>'+str(row[4])+'</td></tr>'
    context= {'data':strdata}
    return render(request, 'MotivatedText.html', context)

def ViewMotivatedPost(request):
    if request.method == 'GET':
       strdata = '<table border=1 align=center width=100%><tr><th>Username</th><th>Post Data</th><th>Post Time</th><th>Depression</th><th>Motivated Post</th></tr><tr>'
       con = get_db_connection()
       with con:
          cur = con.cursor()
          cur.execute("select * FROM postdata")
          rows = cur.fetchall()
          for row in rows: 
             if row[4] != 'Pending':
                strdata+='<td>'+row[0]+'</td><td>'+row[1]+'</td><td>'+str(row[2])+'</td><td>'+str(row[3])+'</td><td>'+str(row[4])+'</td></tr>'
    context= {'data':strdata}
    return render(request, 'ViewMotivatedPost.html', context)

def SearchFriends(request):
    if request.method == 'GET':
       user = get_logged_in_user()
       strdata = '<table border=1 align=center width=100%><tr><th>Username</th><th>Contact No</th><th>Email ID</th><th>Address</th></tr><tr>'
       con = get_db_connection()
       with con:
          cur = con.cursor()
          cur.execute("select * FROM users")
          rows = cur.fetchall()
          for row in rows: 
             if row[0] != user:
                strdata+='<td>'+row[0]+'</td><td>'+row[2]+'</td><td>'+row[3]+'</td><td>'+str(row[4])+'</td></tr>'
    context= {'data':strdata}
    return render(request, 'SearchFriends.html', context)


def UserLogin(request):
    if request.method == 'POST':
      username = request.POST.get('t1', False)
      password = request.POST.get('t2', False)
      index = 0
      con = get_db_connection()
      with con:    
          cur = con.cursor()
          cur.execute("select * FROM users")
          rows = cur.fetchall()
          for row in rows: 
             if row[0] == username and password == row[1]:
                index = 1
                break		
      if index == 1:
       session_path = get_session_file_path()
       with open(session_path,'w') as file:
           file.write(username)
       context= {'data':'welcome '+username}
       return render(request, 'UserScreen.html', context)
      else:
       context= {'data':'login failed'}
       return render(request, 'Login.html', context)

def Signup(request):
    if request.method == 'POST':
      username = request.POST.get('t1', False)
      password = request.POST.get('t2', False)
      contact = request.POST.get('t3', False)
      email = request.POST.get('t4', False)
      address = request.POST.get('t5', False)
      db_connection = get_db_connection()
      db_cursor = db_connection.cursor()
      student_sql_query = "INSERT INTO users(username,password,contact_no,email,address) VALUES('"+username+"','"+password+"','"+contact+"','"+email+"','"+address+"')"
      db_cursor.execute(student_sql_query)
      db_connection.commit()
      print(db_cursor.rowcount, "Record Inserted")
      if db_cursor.rowcount == 1:
       context= {'data':'Signup Process Completed'}
       return render(request, 'Register.html', context)
      else:
       context= {'data':'Error in signup process'}
       return render(request, 'Register.html', context)


def AdminLogin(request):
    if request.method == 'POST':
      username = request.POST.get('t1', False)
      password = request.POST.get('t2', False)
      if username == 'admin' and password == 'admin':
       context= {'data':'welcome '+username}
       return render(request, 'AdminScreen.html', context)
      else:
       context= {'data':'login failed'}
       return render(request, 'Admin.html', context)