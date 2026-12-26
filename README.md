# ZMiTAC 2

### todo:
- judges
- players mgmt
- rules
- player streak
- player matches today (count)
- better ranking (elo maybe?)
- additional info about match

### db:
- matches
  - winner(s)
  - losser(s)
  - billard gamemode

- player
  - points
  - judge
  - admin
  - password
  - description
  - achivements

### in future:
- api?
- notifactions (about new matches)
- bot for fandom dziekana (at least info about matches)

![1](https://raw.githubusercontent.com/suchencjusz/zmitac2/refs/heads/main/1.png)
![2](https://raw.githubusercontent.com/suchencjusz/zmitac2/refs/heads/main/2.png)

# Ussage

### docker compose

```
services:
  db:
    image: postgres:16-alpine
    environment:
      - POSTGRES_USER=zmitac
      - POSTGRES_PASSWORD=zmitac_password
      - POSTGRES_DB=zmitac
    volumes:
      - postgres_data:/var/lib/postgresql/data
    restart: unless-stopped

  web:
    image: suchencjusz/zmitac2:main
    ports:
      - "5001:5001"
    environment:
      - DATABASE_URL=postgresql://zmitac:zmitac_password@db:5432/zmitac
      - SECRET_KEY=change_me
      - ADMIN_NICK=admin
      - ADMIN_PASSWORD=change_me_too
    depends_on:
      - db
    restart: unless-stopped

  cloudflared:
    image: cloudflare/cloudflared
    command: tunnel --token ${TOKEN}
    restart: unless-stopped

volumes:
  postgres_data:
```

### development

```
git clone https://github.com/suchencjusz/zmitac2
cd zmitac2
python3 -m venv venv

# activate venv

pip install -r requirements-dev.txt
```

Linux
```source ./venv/Scripts/activate```

Windows
```.\venv\Scripts\activate```

# .env

```
DEBUG=True
PYTHONPATH=app
SECRET_KEY=
ADMIN_PASSWORD=
```
