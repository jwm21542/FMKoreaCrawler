import csv
import os
import re
import shutil
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.support import expected_conditions as EC
from webdriver_manager.chrome import ChromeDriverManager
import time
from datetime import datetime as dtime
from lxml import etree

# 변수 설정
QUERY = "오세훈"
search_QUERY = urlencode({'query' : QUERY}, encoding = 'utf-8')
URL = f"https://www.fmkorea.com/search.php?mid=home&act=IS&where=&sph_sort=&search_target=&is_keyword=%EC%98%A4%EC%84%B8%ED%9B%88#gsc.sort=date&gsc.tab=&gsc.q=%EC%98%A4%EC%84%B8%ED%9B%88&" 
URL2 = 'https://www.fmkorea.com/search.php?mid=home&act=IS&is_keyword=%EC%98%A4%EC%84%B8%ED%9B%88&where=document&page='
# chromedriver 경로. 비워 두면 시스템 PATH -> webdriver-manager -> Selenium Manager 순서로 찾습니다.
# (환경 변수 CHROMEDRIVER_PATH 로 덮어쓸 수도 있습니다.)
PATH = os.environ.get("CHROMEDRIVER_PATH", "")
WEBSITE = 'https://www.fmkorea.com'

# 결과 CSV 는 한글 깨짐을 막기 위해 UTF-8(BOM) 로 읽고 씁니다.
CSV_ENCODING = 'utf-8-sig'
HEADER = ['title', 'post_time', 'post', 'reply_count', 'reply_content']


# Selenium 4 용 드라이버 생성 함수
def create_driver(options=None):
	"""Selenium 4 에서 동작하는 Chrome 드라이버를 만듭니다.

	Selenium 4 부터 webdriver.Chrome() 은 executable_path 인자를 받지 않습니다
	(3.x 코드는 TypeError: __init__() got an unexpected keyword argument
	'executable_path' 로 죽습니다). 드라이버 경로는 Service 로 넘깁니다.
	"""
	options = options or Options()
	candidates = [PATH, os.environ.get("CHROMEDRIVER_PATH"), shutil.which("chromedriver")]
	executable = next((path for path in candidates if path and os.path.isfile(path)), None)
	if executable:
		service = Service(executable_path=executable)
	else:
		try:
			service = Service(executable_path=ChromeDriverManager().install())
		except Exception as e:
			print(f"webdriver-manager 사용 불가({e}). Selenium Manager 로 대체합니다.")
			service = Service()
	return webdriver.Chrome(service=service, options=options)


def normalize_time(text):
	"""사이트 표기 '2024.04.23 15:59' 를 ISO 표기 '2024-04-23 15:59' 로 바꿉니다."""
	match = re.match(r'^(\d{4})\.(\d{2})\.(\d{2})\s+(\d{2}):(\d{2})', (text or '').strip())
	if match:
		return f"{match.group(1)}-{match.group(2)}-{match.group(3)} {match.group(4)}:{match.group(5)}"
	return (text or '').strip()


def absolute_url(href, base=WEBSITE):
	"""게시글 링크를 절대 주소로 만듭니다.

	검색 결과의 a 태그는 이미 'https://www.fmkorea.com/12345' 처럼 절대 주소를
	돌려주기도 하고 '/12345' 처럼 상대 주소를 돌려주기도 합니다. 예전 코드는
	항상 website 를 앞에 붙여서 'https://www.fmkorea.comhttps://www.fmkorea.com/...'
	처럼 도메인이 두 번 들어간 링크를 만들었습니다.
	"""
	if not href:
		return href
	href = href.strip()
	if href.startswith(('http://', 'https://')):
		return href
	return urljoin(base, href)


# 마지막 페이지까지 클릭 
def go_to_last_page(URL): 
# Set up Chrome options for headless mode
	chrome_options = Options()
	chrome_options.add_argument("--headless")  # Run in headless mode
	chrome_options.add_argument("--disable-gpu")  # Disable GPU acceleration for headless mode

	driver = create_driver(chrome_options)
	# Set implicit wait time
	driver.implicitly_wait(1)

	# Navigate to the URL
	driver.get(URL)

	html = driver.page_source
	soup = BeautifulSoup(html, 'lxml')
	driver.quit()
	return soup


# 마지막 페이지 번호 알아내기 
def get_last_page(URL): 
	soup = go_to_last_page(URL)
	#pagination = soup.find('div', {'class' : 'page'})
	pages = 999
	page_list = []
	#for page in pages[1 :]:
	#	page_list.append(int(page.get_text(strip=True)))
	max_page = 999
	print(f"총 {max_page} 개의 페이지가 있습니다.")
	return max_page


# 게시판 링크 모두 가져오기 
def get_boards(page_num):
    boards = []
    for index, page in enumerate(range(page_num)):
        if page == 0:
            continue
        if page >= 2 :
            break
        boards.append(URL2 + page)
        print(boards[-1])

    return boards

#max_page 원래는 page_num

# 게시글 링크 가져오기 
def get_posts(): 
    global QUERY
    global PAGES
    board_links = get_boards(PAGES)
    posts = []
    for board_link in board_links:
        chrome_options = Options()
        chrome_options.add_argument("--headless")  # Run in headless mode
        chrome_options.add_argument("--disable-gpu")  # Disable GPU acceleration for headless mode

        driver = create_driver(chrome_options)
        # Set implicit wait time
        driver.implicitly_wait(1)
        try:
            driver.get(board_link)
            links = driver.find_element(By.CLASS_NAME, 'searchResult')
            alist = links.find_elements(By.TAG_NAME, 'li')
            
            for link in alist:
                atag = link.find_element(By.TAG_NAME, 'a')
                text = atag.get_attribute('href')
                print(text)
                # 도메인이 두 번 붙지 않도록 절대 주소로 정리
                posts.append(absolute_url(text))

        except Exception as e:
            print(f"Error processing {board_link}: {e}")

        finally:
            driver.quit()
    
    print(f"총 {len(posts)} 개의 글 링크를 찾았습니다.")

    # 게시글 링크 csv로 저장 
    with open(links_file(), mode='w', encoding=CSV_ENCODING, newline='') as post_file:
        writer = csv.writer(post_file)
        for post in posts:
            writer.writerow([post])
    
    return posts


def links_file():
    return f"FMKOREA_{QUERY}_{PAGES}pages_inner_links.csv"


def out_file():
    return f"fmkorea_{QUERY}_{PAGES} pages.csv"


# 이미 모아 둔 링크 CSV 다시 읽기 (재수집 없이 파싱만 다시 할 때 사용)
def load_posts():
    posts = []
    with open(links_file(), mode='r', encoding=CSV_ENCODING, newline='') as post_file:
        for row in csv.reader(post_file):
            if row and row[0].strip():
                # 예전에 만들어진 '도메인 두 번' 링크도 여기서 바로잡습니다.
                posts.append(absolute_url(row[0]))
    print(f"이미 저장된 링크 {len(posts)} 개를 불러왔습니다.")
    return posts


# 한 페이지에서 정보 가져오기 
def extract_info(driver, URL, wait_time=1, delay_time=1): 
	try:
		# Set implicit wait time
		driver.implicitly_wait(wait_time)

		# Navigate to the URL
		driver.get(URL)
		html = driver.page_source
		time.sleep(delay_time)

		soup = BeautifulSoup(html, 'lxml')
   
		title = soup.find('div', {'class' : 'top_area ngeb'}).find('h1', {'class' : 'np_18px'}).find('span', {'class' :'np_18px_span'}).get_text(strip=True)  #잘 찾아짐
		print('Title: ' , title)
		post_time = normalize_time(soup.find('div', {'class' : 'top_area ngeb'}).find('span', {'class' : 'date m_no'}).get_text(strip=True)) #잘 찾아짐
		print('Time: ', post_time)
		post = soup.find('article').get_text(strip=True) 
		
		print('Post: ', post)

		reply_cnt = 1
		reply_content = ""
		replies = soup.find_all('div', {'class' : 'comment-content'})
		print(replies)
		
		for reply in replies:
			reply_content += reply.get_text(strip=True).replace('\n', '').replace('\r', '').replace('\t','') + "\n"
		print(reply_content)

		print(URL, "완료")

		return {'title' : title, 'post_time' :post_time, 'post' : post, 'reply_count' : reply_cnt, 'reply_content' : reply_content}
	except Exception as e:
		print(f"에러발생: {e}")
		print(URL, "에러")
		return None


def get_contents(): 
	post_links = load_posts() if os.path.exists(links_file()) else get_posts()

	chrome_options = Options()
	chrome_options.add_argument("--headless")  # Run in headless mode
	chrome_options.add_argument("--disable-gpu")  # Disable GPU acceleration for headless mode
	driver = create_driver(chrome_options)

	try:
		save_to_file()
		for post_link in post_links:
			content = extract_info(driver, post_link)
			if content is not None:
				append_to_file(out_file(), content)
			else:
				append_to_file(out_file(), {'title' : '', 'post_time' : '', 'post' : '', 'reply_count' : 0, 'reply_content' : ''})
	finally:
		driver.quit()
	return print("모든 작업이 완료되었습니다.")


# 저장 파일 만드는 함수 
def save_to_file(): 
	global QUERY
	global PAGES
	with open(out_file(), mode='w', encoding=CSV_ENCODING, newline='') as file:
		writer = csv.writer(file)
		writer.writerow(HEADER)
	return out_file()

# 파일 열어서 쓰는 함수 
def append_to_file(file_name, dictionary): 
	with open(file_name, mode='a', encoding=CSV_ENCODING, newline='') as file:
		writer = csv.writer(file)
		writer.writerow(list(dictionary.values()))
	return 


# 함수 실행 
PAGES = get_last_page(URL)
fmkorea_results = save_to_file()
get_contents()
