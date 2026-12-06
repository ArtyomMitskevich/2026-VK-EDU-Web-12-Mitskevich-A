# ДЗ № 6. Gunicorn, nginx и нагрузочное тестирование

## Конфигурация

- `gunicorn.conf.py` запускает `application.wsgi:application` с двумя синхронными воркерами. При старте контейнера Django применяет миграции и собирает статику командой `collectstatic`.
- `wsgi_demo.py` работает отдельно на порту `8081`. На `/` он возвращает списки GET- и POST-параметров в JSON. Повторяющиеся значения сохраняются. Для POST используется `application/x-www-form-urlencoded`.
- `nginx/default.conf` занимает 45 строк. nginx отдаёт собранную статику из `/app/static`, загруженные файлы из `/app/uploads` и проксирует страницы Django через `upstream`. Для статики и загрузок задан `Cache-Control: max-age=3600`. gzip включён для HTML, CSS, JavaScript, JSON и SVG.
- Для замеров `/benchmark/` проксируется в отдельное WSGI-приложение, а `/benchmark-cache/` проксирует тот же ответ с `proxy_cache` на одну минуту. Маршруты Django идут через отдельный `upstream`.

## Как проверял

- `nginx -t` подтвердил конфигурацию. В браузере `http://localhost/sample.html` вернул HTTP 200. Через nginx также открылись главная, страница входа, CSS админки и SVG из статики.
- Для проверки приоритета создал одноимённые SVG с разным содержимым в `/app/uploads` и `/app/static/uploads`. Запрос `/uploads/hw6-priority.svg` вернул файл из `/app/uploads`. Прежний адрес `/media/hw6-priority.svg` вернул тот же файл.
- Запрос `sample.html` с `Accept-Encoding: gzip` вернул `Content-Encoding: gzip`. Содержимое после распаковки совпало с исходным файлом.
- Для одного нового ключа первый GET к `/benchmark-cache/` вернул `X-Cache-Status: MISS`, второй вернул `HIT`. Тело ответа совпало.
- Проверил отдельный WSGI-скрипт запросом с повторяющимися параметрами и пустым значением. Пример команды приведён ниже. Все 22 теста Django прошли.

```bash
curl 'http://localhost:8081/?tag=a&tag=b&empty=' \
  --data 'name=Artyom&option=1&option=2'
curl -sD - -o /dev/null 'http://localhost/benchmark-cache/?check=1'
curl -sD - -o /dev/null 'http://localhost/benchmark-cache/?check=1'
```

## Как запускал ab

Замеры выполнены 6 декабря 2026 года в Docker Desktop на Linux x86_64 с 16 логическими процессорами (Intel Core i7-12650H). Версии серверов — nginx 1.30.7 и Gunicorn 27.0.1. Клиент — ApacheBench 2.3. Контейнер с `ab` работал в той же сети Compose. Стенд включал PostgreSQL и временную сборку Redis 8.0.5 из пакета Ubuntu. Загрузка образов Centrifugo и MailDev из Docker Hub завершилась тайм-аутом.

Во всех пяти случаях тело ответа составляло 753 байта. nginx и Gunicorn отдавали один файл `sample.html`. В динамическом варианте WSGI заменял 20 цифр-заглушек на метку времени такой же длины. Перед каждым замером отправил 500 запросов для прогрева, затем 5 000 запросов с параллельностью 20. `ab` использовал обычные GET-запросы без keep-alive и gzip. Замер с `proxy_cache` проведён на прогретом кэше.

Команды внутри сети Compose приведены ниже. При запуске с хоста доступны соответствующие адреса `http://127.0.0.1` для nginx и `http://127.0.0.1:8081` для Gunicorn.

```bash
ab -n 5000 -c 20 http://nginx/sample.html
ab -n 5000 -c 20 http://wsgi:8081/sample.html
ab -n 5000 -c 20 http://wsgi:8081/benchmark/
ab -n 5000 -c 20 http://nginx/benchmark/
ab -n 5000 -c 20 http://nginx/benchmark-cache/
```

## Результаты

| Сценарий | Время, с | Запросов/с | 95-й перцентиль, мс | Ошибки |
|---|---:|---:|---:|---:|
| Статика напрямую через nginx | 0,631 | 7919,42 | 4 | 0 |
| Статика напрямую через Gunicorn | 1,578 | 3168,63 | 10 | 0 |
| Динамика напрямую через Gunicorn | 1,132 | 4415,35 | 7 | 0 |
| Динамика через nginx, без кэша | 1,717 | 2912,59 | 10 | 0 |
| Динамика через nginx, с кэшем | 0,643 | 7780,93 | 4 | 0 |

1. nginx отдал статический файл в **2,50 раза** быстрее Gunicorn на том же файле и в **1,79 раза** быстрее прямого динамического WSGI-ответа по числу запросов в секунду.
2. `proxy_cache` повысил пропускную способность проксируемого динамического маршрута в **2,67 раза**. Его 95-й перцентиль сократился с 10 до 4 мс.

## Полный вывод ab

<details>
<summary>1. Статика напрямую через nginx</summary>

```text
This is ApacheBench, Version 2.3 <$Revision: 1923142 $>
Copyright 1996 Adam Twiss, Zeus Technology Ltd, http://www.zeustech.net/
Licensed to The Apache Software Foundation, http://www.apache.org/

Benchmarking nginx (be patient)


Server Software:        nginx/1.30.7
Server Hostname:        nginx
Server Port:            80

Document Path:          /sample.html
Document Length:        753 bytes

Concurrency Level:      20
Time taken for tests:   0.631 seconds
Complete requests:      5000
Failed requests:        0
Total transferred:      5390000 bytes
HTML transferred:       3765000 bytes
Requests per second:    7919.42 [#/sec] (mean)
Time per request:       2.525 [ms] (mean)
Time per request:       0.126 [ms] (mean, across all concurrent requests)
Transfer rate:          8337.05 [Kbytes/sec] received

Connection Times (ms)
              min  mean[+/-sd] median   max
Connect:        0    1   0.5      1       5
Processing:     0    2   0.7      1       6
Waiting:        0    1   0.6      1       5
Total:          1    2   0.9      2       7
WARNING: The median and mean for the processing time are not within a normal deviation
        These results are probably not that reliable.

Percentage of the requests served within a certain time (ms)
  50%      2
  66%      3
  75%      3
  80%      3
  90%      4
  95%      4
  98%      5
  99%      5
 100%      7 (longest request)
```

</details>

<details>
<summary>2. Статика напрямую через Gunicorn</summary>

```text
This is ApacheBench, Version 2.3 <$Revision: 1923142 $>
Copyright 1996 Adam Twiss, Zeus Technology Ltd, http://www.zeustech.net/
Licensed to The Apache Software Foundation, http://www.apache.org/

Benchmarking wsgi (be patient)


Server Software:        gunicorn
Server Hostname:        wsgi
Server Port:            8081

Document Path:          /sample.html
Document Length:        753 bytes

Concurrency Level:      20
Time taken for tests:   1.578 seconds
Complete requests:      5000
Failed requests:        0
Total transferred:      4535000 bytes
HTML transferred:       3765000 bytes
Requests per second:    3168.63 [#/sec] (mean)
Time per request:       6.312 [ms] (mean)
Time per request:       0.316 [ms] (mean, across all concurrent requests)
Transfer rate:          2806.59 [Kbytes/sec] received

Connection Times (ms)
              min  mean[+/-sd] median   max
Connect:        0    0   0.1      0       3
Processing:     1    6   1.8      6      15
Waiting:        1    6   1.8      6      14
Total:          2    6   1.8      6      15

Percentage of the requests served within a certain time (ms)
  50%      6
  66%      7
  75%      7
  80%      7
  90%      9
  95%     10
  98%     11
  99%     12
 100%     15 (longest request)
```

</details>

<details>
<summary>3. Динамика напрямую через Gunicorn</summary>

```text
This is ApacheBench, Version 2.3 <$Revision: 1923142 $>
Copyright 1996 Adam Twiss, Zeus Technology Ltd, http://www.zeustech.net/
Licensed to The Apache Software Foundation, http://www.apache.org/

Benchmarking wsgi (be patient)


Server Software:        gunicorn
Server Hostname:        wsgi
Server Port:            8081

Document Path:          /benchmark/
Document Length:        753 bytes

Concurrency Level:      20
Time taken for tests:   1.132 seconds
Complete requests:      5000
Failed requests:        0
Total transferred:      4535000 bytes
HTML transferred:       3765000 bytes
Requests per second:    4415.35 [#/sec] (mean)
Time per request:       4.530 [ms] (mean)
Time per request:       0.226 [ms] (mean, across all concurrent requests)
Transfer rate:          3910.87 [Kbytes/sec] received

Connection Times (ms)
              min  mean[+/-sd] median   max
Connect:        0    0   0.1      0       1
Processing:     1    4   1.4      4      12
Waiting:        1    4   1.4      4      12
Total:          2    4   1.4      4      12

Percentage of the requests served within a certain time (ms)
  50%      4
  66%      5
  75%      5
  80%      5
  90%      6
  95%      7
  98%      9
  99%      9
 100%     12 (longest request)
```

</details>

<details>
<summary>4. Динамика через nginx, без кэша</summary>

```text
This is ApacheBench, Version 2.3 <$Revision: 1923142 $>
Copyright 1996 Adam Twiss, Zeus Technology Ltd, http://www.zeustech.net/
Licensed to The Apache Software Foundation, http://www.apache.org/

Benchmarking nginx (be patient)


Server Software:        nginx/1.30.7
Server Hostname:        nginx
Server Port:            80

Document Path:          /benchmark/
Document Length:        753 bytes

Concurrency Level:      20
Time taken for tests:   1.717 seconds
Complete requests:      5000
Failed requests:        0
Total transferred:      4670000 bytes
HTML transferred:       3765000 bytes
Requests per second:    2912.59 [#/sec] (mean)
Time per request:       6.867 [ms] (mean)
Time per request:       0.343 [ms] (mean, across all concurrent requests)
Transfer rate:          2656.60 [Kbytes/sec] received

Connection Times (ms)
              min  mean[+/-sd] median   max
Connect:        0    0   0.3      0       4
Processing:     2    7   1.8      6      16
Waiting:        2    6   1.8      6      16
Total:          3    7   1.8      7      16

Percentage of the requests served within a certain time (ms)
  50%      7
  66%      7
  75%      8
  80%      8
  90%      9
  95%     10
  98%     11
  99%     12
 100%     16 (longest request)
```

</details>

<details>
<summary>5. Динамика через nginx, с кэшем</summary>

```text
This is ApacheBench, Version 2.3 <$Revision: 1923142 $>
Copyright 1996 Adam Twiss, Zeus Technology Ltd, http://www.zeustech.net/
Licensed to The Apache Software Foundation, http://www.apache.org/

Benchmarking nginx (be patient)


Server Software:        nginx/1.30.7
Server Hostname:        nginx
Server Port:            80

Document Path:          /benchmark-cache/
Document Length:        753 bytes

Concurrency Level:      20
Time taken for tests:   0.643 seconds
Complete requests:      5000
Failed requests:        0
Total transferred:      4775000 bytes
HTML transferred:       3765000 bytes
Requests per second:    7780.93 [#/sec] (mean)
Time per request:       2.570 [ms] (mean)
Time per request:       0.129 [ms] (mean, across all concurrent requests)
Transfer rate:          7256.63 [Kbytes/sec] received

Connection Times (ms)
              min  mean[+/-sd] median   max
Connect:        0    1   0.5      1       5
Processing:     0    2   0.6      1       6
Waiting:        0    1   0.5      1       5
Total:          1    3   0.8      2       8
WARNING: The median and mean for the processing time are not within a normal deviation
        These results are probably not that reliable.
WARNING: The median and mean for the total time are not within a normal deviation
        These results are probably not that reliable.

Percentage of the requests served within a certain time (ms)
  50%      2
  66%      3
  75%      3
  80%      3
  90%      4
  95%      4
  98%      5
  99%      6
 100%      8 (longest request)
```

</details>

[Задание № 6](https://github.com/Highoc/web-tasks/blob/master/homeworks/markdown/task-6.md) · [Техническое задание курса](https://github.com/Highoc/web-tasks/blob/master/homeworks/markdown/technical_details.md)
