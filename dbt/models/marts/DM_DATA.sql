with giorno as (
    select unnest(generate_series(
        (select date_trunc('year', min(DT_RILEVAZIONE)) from {{ ref('ODS_MIMIT_PREZZO_CARBURANTE') }}),
        (
            select date_trunc('year', max(DT_RILEVAZIONE)) + interval 1 year - interval 1 day
            from {{ ref('ODS_MIMIT_PREZZO_CARBURANTE') }}
        ),
        interval 1 day
    ))::date as DT_GIORNO
)

select
    strftime(DT_GIORNO, '%Y%m%d')::integer as ID_DATA,
    DT_GIORNO,
    year(DT_GIORNO) as NR_ANNO,
    quarter(DT_GIORNO) as NR_TRIMESTRE,
    month(DT_GIORNO) as NR_MESE,
    isodow(DT_GIORNO) as NR_GIORNO_SETTIMANA,
    now() as TS_CARICAMENTO
from giorno
