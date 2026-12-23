-- Ultima rilevazione disponibile, sola rete stradale. La media regionale è pesata
-- sul numero di prezzi, non è una media delle medie provinciali.
with ultima as (
    select max(DT_RILEVAZIONE) as DT_RILEVAZIONE
    from {{ ref('FT_PREZZO_CARBURANTE') }}
)

select
    md5(concat_ws('|', r.CD_REGIONE, f.CD_CARBURANTE, f.FL_SELF)) as ID_PREZZO_CARBURANTE_REGIONE,
    f.FK_REGIONE,
    r.CD_REGIONE,
    r.DE_REGIONE,
    f.CD_CARBURANTE,
    f.CD_UNITA_MISURA,
    f.FL_SELF,
    f.DT_RILEVAZIONE,
    round(sum(f.IM_PREZZO_SOMMA_EUR) / sum(f.NR_PREZZO_N), 4) as IM_PREZZO_MEDIO_EUR,
    sum(f.NR_PREZZO_N)::integer as NR_PREZZO_N,
    now() as TS_CARICAMENTO
from {{ ref('FT_PREZZO_CARBURANTE') }} as f
inner join ultima as u on f.DT_RILEVAZIONE = u.DT_RILEVAZIONE
inner join {{ ref('DM_REGIONE') }} as r on f.FK_REGIONE = r.ID_REGIONE
where f.CD_TIPO_IMPIANTO = 'STRADALE'
group by all
