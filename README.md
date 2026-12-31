# NetBox Hardware Stock · 0.6.0

[English](#english) · [Italiano](#italiano)

## English

**Testing build 0.6.0 for NetBox 4.7.8.** Hardware Stock tracks spare parts across sites and storage bins. It records purchases, separates available units from reserved or faulty ones and keeps a permanent history for each tracked asset.

**Development credit** — OpenAI Codex developed the plugin implementation, migrations, tests and documentation from the maintainer’s requirements and feedback. The maintainer defines the warehouse workflow, supplies the use cases and evaluates the results.

### One model, many physical units

A catalog item represents a model, such as a Dell PERC H730P Mini. Set its manufacturer, category, part number and optional NetBox Module Type once. In **Hardware Catalog → Edit**, add up to two reference photos, for example a front view and a connector view. They appear in the catalog, dashboard and every linked asset. Replacing a model photo updates the entire group.

Upload still JPEG or PNG files up to 8 MiB and 24 megapixels each. Only resized JPEGs and thumbnails are stored. Original files and location metadata are discarded. Viewing a photo requires access to the catalog entry.

### Warehouse workflow

| Task | Where to go |
| --- | --- |
| Find available parts | **Dashboard** or **Stock**. Combine name, brand, category, part number, serial, supplier, site and status filters. |
| Record a purchase | **Suppliers → Purchases → Receipt**. Select the item, quantity and bin, then enter the order reference and date. |
| Track an individual unit | Enter a serial or asset tag during receipt, or select **Track one unit** in existing stock. Its UUID survives module removal. |
| Install or return a component | **Hardware Assets → Asset → Install on Device** or **Return to Stock**. NetBox checks the selected bay. Dependent resources block removal. |
| Plan purchases | **Low Stock** lists shortages, configurable alerts and a CSV export. |

Cables and other bulk items can be counted without serials. Supplier attribution for loose stock is an estimate based on FIFO within each bin. Only assets in the **In Stock** state count as available.

### Testing and updates

This repository uses Git SHA-256. Use a recent Git client when cloning it.

Start with the [operations guide](docs/OPERATIONS.md) for a dedicated Docker Compose environment or native test installation. The demo creates two sites, ten catalog items and four tracked assets. It creates no fictitious server.

Read the [compatibility checklist](COMPATIBILITY.md) before upgrading. Run `python manage.py hwstock_check` before and after the migration. See [how the code works](docs/ARCHITECTURE.md), [security reviews](SECURITY.md) and the [changelog](CHANGELOG.md). NetBox 5 compatibility has not been verified.

The repository is public for evaluation. This is a development build. No distribution license has been selected and no release or PyPI package has been published for this version.

## Italiano

**Versione di prova 0.6.0 per NetBox 4.7.8.** Hardware Stock gestisce i ricambi in più datacenter e ubicazioni. Registra gli acquisti, distingue i pezzi disponibili da quelli prenotati o guasti e conserva lo storico di ogni componente tracciato.

**Crediti di sviluppo** — OpenAI Codex ha sviluppato il codice del plugin, le migrazioni, i test e la documentazione sulla base dei requisiti e delle indicazioni del responsabile del progetto. Quest’ultimo definisce il flusso di magazzino, fornisce i casi d’uso e verifica i risultati.

### Un modello, tanti esemplari

Ogni articolo di catalogo rappresenta un modello, per esempio un Dell PERC H730P Mini. Imposta una sola volta produttore, categoria, part number ed eventuale Module Type di NetBox. Da **Hardware Catalog → Edit** puoi aggiungere fino a due foto di riferimento, per esempio il fronte e i connettori. Le foto compaiono nel catalogo, nella dashboard e nelle schede di tutti gli esemplari collegati. Basta sostituire una foto nel catalogo per aggiornarla ovunque.

Puoi caricare immagini statiche JPEG o PNG fino a 8 MiB e 24 megapixel ciascuna. Il plugin conserva le immagini JPEG ridimensionate e le miniature. Scarta i file originali e i dati di geolocalizzazione. Per vedere una foto serve il permesso di consultare il relativo articolo.

### Uso del magazzino

| Operazione | Percorso |
| --- | --- |
| Cercare ricambi | **Dashboard** o **Stock**. Combina i filtri per nome, marca, categoria, part number, seriale, fornitore, sito e stato. |
| Registrare un acquisto | **Suppliers → Purchases → Receipt**. Seleziona articolo, quantità e ubicazione, poi indica data e riferimento ordine. |
| Tracciare un pezzo | Inserisci il seriale o l’asset tag al carico oppure scegli **Track one unit** su una giacenza esistente. L’UUID rimane invariato anche dopo la rimozione del modulo. |
| Installare o recuperare un componente | **Hardware Assets → Scheda del pezzo → Install on Device** oppure **Return to Stock**. NetBox verifica lo slot e il plugin blocca la rimozione se ci sono risorse dipendenti. |
| Pianificare gli acquisti | **Low Stock** mostra i ricambi da riordinare, gli avvisi configurabili e l’esportazione CSV. |

Cavi e accessori possono essere gestiti a quantità. Per il materiale sfuso, il plugin stima la provenienza applicando il criterio FIFO in ciascuna ubicazione. Tra i componenti tracciati, soltanto quelli in stato **In Stock** contribuiscono alla disponibilità.

### Prove e aggiornamenti

Il repository usa Git SHA-256. Per clonarlo usa una versione recente di Git.

La [guida operativa](docs/OPERATIONS.md) spiega come preparare un ambiente Docker Compose dedicato o un’installazione nativa di prova. La demo crea due siti, dieci articoli e quattro pezzi tracciati. Non crea server fittizi.

Prima di aggiornare consulta la [guida alla compatibilità](COMPATIBILITY.md). Esegui `python manage.py hwstock_check` prima e dopo la migrazione. Sono disponibili anche la [spiegazione del codice](docs/ARCHITECTURE.md), le [verifiche di sicurezza](SECURITY.md) e il [registro delle modifiche](CHANGELOG.md). La compatibilità con NetBox 5 è ancora da verificare.

Il repository è pubblico per consentire la valutazione del progetto. La licenza di distribuzione verrà scelta prima della pubblicazione. Per questa versione di sviluppo non sono stati pubblicati né una release né un pacchetto PyPI.
