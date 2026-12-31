# NetBox Hardware Stock v0.1.0 — alpha

Plugin di prova per NetBox 4.7.x, riferimento 4.7.8. Non installare in produzione
finché non è stato collaudato. Usa tabelle proprie: nessun server, Inventory Item
o Module esistente viene creato o modificato.

## Cosa contiene
- Catalogo categorie e hardware, produttori NetBox, descrizione, part number, compatibilità.
- Fornitori, ubicazioni fisiche collegate ai Site NetBox (es. Armadio A / Scaffale 3).
- Carico da fornitore, scarico, recupero funzionante, trasferimento atomico e rettifica.
- Storico con riferimento ordine/ticket, utente e Device opzionale.
- Dashboard filtrabile per datacenter, ricerca e stato, soglie minime per articolo/datacenter.
- Soglia automatica 1 al primo carico; si può impostare prima di un arrivo.
- Saldi a zero conservati. Stock disponibile mai negativo.

Consegne: un movimento per articolo; il fornitore è nello storico del carico, non
nel saldo residuo. Si assume materiale utilizzabile: non caricare componenti guasti.

## Installazione su staging (NetBox installato nativamente)
1. Usa una VM di test con NetBox 4.7.8, PostgreSQL e Redis. Non riutilizzare il DB di produzione.
   Esegui uno snapshot di staging. I percorsi qui assumono /opt/netbox e i servizi standard.
2. Dal repository genera il wheel con `python -m pip wheel --no-deps . -w dist`
   e copialo su staging (es. /tmp/netbox_hardware_stock-0.1.0-py3-none-any.whl).
3. Installa nel virtualenv:
   ```bash
   /opt/netbox/venv/bin/python -m pip install /tmp/netbox_hardware_stock-0.1.0-py3-none-any.whl
   ```
4. In /opt/netbox/netbox/netbox/configuration.py aggiungi
   `'netbox_hardware_stock'` all'elenco PLUGINS esistente (non sovrascriverlo).
5. Verifica e applica le migrazioni SOLO su staging:
   ```bash
   cd /opt/netbox/netbox
   /opt/netbox/venv/bin/python manage.py check
   /opt/netbox/venv/bin/python manage.py makemigrations netbox_hardware_stock --check --dry-run
   /opt/netbox/venv/bin/python manage.py migrate --plan
   /opt/netbox/venv/bin/python manage.py migrate
   /opt/netbox/venv/bin/python manage.py collectstatic --no-input
   systemctl restart netbox netbox-rq
   ```
   Se check/makemigrations falliscono, fermati e conserva il messaggio.
6. Accedi con un superuser: Plugins > Hardware Stock, oppure /plugins/hardware-stock/.
   Con Docker serve invece un'immagine NetBox personalizzata che contenga il wheel
   (sia web sia worker) e l'abilitazione del plugin. Usare un compose/progetto separato
   con database e volumi autonomi. Non eseguire i comandi systemctl dentro i container.

## Collaudo
1. Crea due Site se non esistono, due ubicazioni (una per site), categoria SSD, articolo
   SSD SAS 1.92 TB, fornitore Demo.
2. Carico 20 SSD nel primo DC; atteso 20. Verifica storico e fornitore.
3. Imposta soglia minima 8 nel primo DC.
4. Scarico 2 (device opzionale); atteso 18, nessun cambiamento sull'hardware installato.
5. Trasferisci 5 al secondo DC; attesi 13 e 5, totale 18.
6. Scarica 14 dal primo DC: deve fallire, nessuna variazione.
7. Scarica 13 dal primo DC: atteso zero, riga rossa e ancora visibile.
8. Recupera 3 nel primo DC: atteso 3, sotto scorta.
9. Verifica ricerca, filtri, note, rettifica e accesso negato a un utente non superuser.
10. Ripeti un trasferimento simultaneo da due sessioni con disponibilità insufficiente
    (uno solo deve passare).

Test unitari indipendenti (eseguiti durante la preparazione, dalla directory sorgente):
```bash
python -m unittest discover -s tests -v
```

Test d'integrazione Django inclusi ma NON eseguiti in questo ambiente; su staging
configura i permessi di creazione del database di test e usa:
```bash
cd /opt/netbox/netbox
/opt/netbox/venv/bin/python manage.py test netbox_hardware_stock.tests --noinput
```

## Limitazioni alpha
Non ancora testato su un'istanza NetBox reale. Accesso limitato ai superuser
per la fase di prova. Notifiche esterne, API REST, CSV, seriali, dati di garanzia,
permessi granulari, carico multi-articolo, selezione dinamica degli elementi
e quarantena guasti non ancora implementati. Le soglie sono allarmi visivi in dashboard.
I dati non si cancellano dall'interfaccia e le correzioni passano da movimenti.
Il plugin non ha ancora un meccanismo anti-doppio invio o un audit NetBox nativo.
Per disabilitarlo, ripristina la configurazione precedente e riavvia i servizi;
le tabelle rimangono nel database. Per la prova preferire lo snapshot iniziale.
