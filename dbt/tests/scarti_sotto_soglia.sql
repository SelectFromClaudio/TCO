-- Fallisce per ogni giorno in cui la quota di prezzi scartati supera la soglia.
select
    DT_RILEVAZIONE,
    100.0 * count(DE_MOTIVO_SCARTO) / count(*) as PC_SCARTO
from {{ ref('WK_PREZZO_CARBURANTE_CONTROLLO') }}
group by DT_RILEVAZIONE
having 100.0 * count(DE_MOTIVO_SCARTO) / count(*) > {{ var('soglia_scarti_percentuale') }}
