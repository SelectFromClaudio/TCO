select distinct
    md5(CD_REGIONE) as ID_REGIONE,
    CD_REGIONE,
    DE_REGIONE,
    now() as TS_CARICAMENTO
from {{ ref('RF_PROVINCIA') }}
