select *
from {{ ref('WK_PREZZO_CARBURANTE_CONTROLLO') }}
where DE_MOTIVO_SCARTO is not null
