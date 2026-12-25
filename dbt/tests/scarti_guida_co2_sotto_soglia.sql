-- Fallisce se un'edizione della guida ha troppi scarti: di solito vuol dire che il PDF è stato letto male.
select
    NR_ANNO_EDIZIONE,
    100.0 * count(DE_MOTIVO_SCARTO) / count(*) as PC_SCARTO
from {{ ref('WK_VEICOLO_MIMIT') }}
group by NR_ANNO_EDIZIONE
having 100.0 * count(DE_MOTIVO_SCARTO) / count(*) > {{ var('soglia_scarti_percentuale') }}
