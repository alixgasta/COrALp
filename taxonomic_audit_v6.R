SCRIPT_VERSION <- "6.0.0"
BASE_DIR <- Sys.getenv("TAXON_BASE_DIR", "C:/percorso/RICONCILIAZIONE")
INPUT <- Sys.getenv("TAXON_INPUT", file.path(BASE_DIR, "NEW_WCVP_taxonomic_enrichment.xlsx"))
SHEET <- "LatinAlps_SpeciesDB_v0.2"
WCVP_FILE <- file.path(BASE_DIR, "wcvp_names.csv")
WFO_FILE <- file.path(BASE_DIR, "classification.csv")
WCVP_DELIM <- "|"
WFO_DELIM <- "\t"
OUTPUT <- Sys.getenv("TAXON_OUTPUT", file.path(BASE_DIR, "Enriched_taxonomic_reconciliation_v6.xlsx"))
EXPECTED_RECORDS <- 5459L
WCVP_RELEASE <- Sys.getenv("TAXON_WCVP_RELEASE", NA_character_)
WFO_RELEASE <- Sys.getenv("TAXON_WFO_RELEASE", NA_character_)
WCVP_DOWNLOAD_URL <- NA_character_
WFO_DOWNLOAD_URL <- NA_character_
WCVP_DOWNLOAD_DATE <- NA_character_
WFO_DOWNLOAD_DATE <- NA_character_
REQUIRE_RELEASE_METADATA <- FALSE
ARCHIVE_SOURCES <- TRUE
ARCHIVE_DIR <- file.path(BASE_DIR, "archivio_fonti_v6")
VALIDATION_SEED <- 20261124L
VALIDATION_SAMPLE_N <- 300L
VALIDATION_REFERENCE <- NA_character_
RUN_RWCVP_COMPARISON <- FALSE
PREVIOUS_OUTPUT <- file.path(BASE_DIR, "Enriched_taxonomic_reconciliation_STRICT.xlsx")
IPNI_FILE <- NA_character_

clean <- function(x) {
  x <- trimws(gsub("[[:space:]]+", " ", as.character(x)))
  x[is.na(x) | x == ""] <- NA_character_
  x
}
wcvp_key <- function(x) {
  x <- clean(x)
  x <- sub("^([0-9]+)\\.0+$", "\\1", x)
  x[!is.na(x) & !grepl("^[0-9]+$", x)] <- NA_character_
  x
}
name_key <- function(x) {
  x <- clean(x)
  x <- gsub("(^| )x(?= )", "\\1×", x, perl = TRUE)
  x
}
author_key <- function(x) gsub("[[:space:]]+", "", clean(x))
ipni_key <- function(x) {
  x <- clean(x)
  x <- sub("^urn:lsid:ipni.org:names:", "", x, ignore.case = TRUE)
  x <- sub("^https?://(www\\.)?ipni\\.org/n/", "", x, ignore.case = TRUE)
  x <- sub("/$", "", x)
  x[!is.na(x) & !grepl("^[0-9]+-[0-9]+$", x)] <- NA_character_
  x
}
wfo_key <- function(x) {
  x <- clean(x)
  x <- sub("^https?://(www\\.)?worldfloraonline\\.org/taxon/", "", x, ignore.case=TRUE)
  x <- sub("/$", "", x)
  x[!is.na(x) & !grepl("^wfo-[0-9]+$", x)] <- NA_character_
  x
}
read_id_aliases <- function(dat, aliases, normalizer, date_rows=integer()) {
  cols <- names(dat)[tolower(names(dat)) %in% tolower(aliases)]
  n <- nrow(dat)
  raw <- rep(NA_character_,n); id <- raw; origin <- raw
  status <- rep("ASSENTE",n)
  for(i in seq_len(n)) {
    vals <- vapply(cols,function(k) clean(dat[[k]][i]),character(1))
    keep <- !is.na(vals)
    if(!any(keep)) next
    vals <- vals[keep]; used <- cols[keep]; norm <- normalizer(vals)
    raw[i] <- paste(paste0(used,"=",vals),collapse=" | ")
    origin[i] <- paste(used,collapse=";")
    if(i %in% date_rows) { status[i] <- "CELLA_DATA_EXCEL"; next }
    if(anyNA(norm)) { status[i] <- "FORMATO_NON_VALIDO"; next }
    if(length(unique(norm))>1L) { status[i] <- "CONFLITTO_ALIAS"; next }
    id[i] <- norm[1L]
    status[i] <- if(length(vals)>1L) "ALIAS_CONCORDANTI" else "LETTO"
  }
  data.frame(raw=raw,id=id,columns=origin,status=status,stringsAsFactors=FALSE)
}
input_ids <- function(dat,date_rows=integer()) {
  list(WCVP=read_id_aliases(dat,c("WCVP_ID"),wcvp_key),
       WFO=read_id_aliases(dat,c("WFO_ID"),wfo_key),
       IPNI=read_id_aliases(dat,c("IPNI","IPNI_ID"),ipni_key,date_rows))
}
excel_ipni_dates <- function(path,sheet,dat) {
  cols <- which(tolower(names(dat)) %in% c("ipni","ipni_id"))
  if(!length(cols)) return(integer())
  types <- rep("skip",ncol(dat)); types[cols] <- "list"
  cells <- readxl::read_excel(path,sheet=sheet,col_types=types,.name_repair="minimal")
  if(nrow(cells)!=nrow(dat)) stop("Numero righe diverso nella lettura dei tipi IPNI")
  flags <- rep(FALSE,nrow(dat))
  for(k in seq_len(ncol(cells))) flags <- flags | vapply(cells[[k]],function(v)
    inherits(v,"Date") || inherits(v,"POSIXt"),logical(1))
  which(flags)
}
logical_flag <- function(x) {
  x <- tolower(clean(x)); out <- rep(NA,length(x))
  out[x %in% c("true","t","1","yes","y")] <- TRUE
  out[x %in% c("false","f","0","no","n")] <- FALSE
  out
}
require_cols <- function(d, cols, label) {
  missing <- setdiff(cols, names(d))
  if (length(missing)) stop(label, ": colonne obbligatorie mancanti: ",
                            paste(missing, collapse = ", "))
}
column <- function(d, name) {
  if (name %in% names(d)) clean(d[[name]]) else rep(NA_character_, nrow(d))
}
standardize <- function(d, source) {
  if (source == "WCVP") {
    names(d) <- tolower(trimws(names(d)))
    require_cols(d, c("plant_name_id", "taxon_name", "taxon_authors",
                      "taxon_status", "accepted_plant_name_id", "ipni_id", "taxon_rank"), source)
    z <- data.frame(id = wcvp_key(column(d, "plant_name_id")),
                    name = column(d, "taxon_name"), author = column(d, "taxon_authors"),
                    rank = column(d, "taxon_rank"), genus = column(d, "genus"),
                    status = column(d, "taxon_status"), parent = wcvp_key(column(d, "accepted_plant_name_id")),
                    family = column(d, "family"), lifeform = column(d, "lifeform_description"),
                    ipni_raw = column(d, "ipni_id"),
                    homotypic_raw=column(d,"homotypic_synonym"),stringsAsFactors = FALSE)
  } else {
    require_cols(d, c("taxonID", "scientificName", "scientificNameAuthorship",
                      "taxonomicStatus", "acceptedNameUsageID", "scientificNameID", "taxonRank"), source)
    z <- data.frame(id = wfo_key(d$taxonID), name = column(d, "scientificName"),
                    author = column(d, "scientificNameAuthorship"),
                    rank = column(d, "taxonRank"), genus = column(d, "genus"),
                    status = column(d, "taxonomicStatus"), parent = wfo_key(d$acceptedNameUsageID),
                    family = column(d, "family"), lifeform = NA_character_,
                    ipni_raw = column(d, "scientificNameID"),
                    homotypic_raw=column(d,"homotypic_synonym"),stringsAsFactors = FALSE)
    for (i in which(!is.na(z$name) & !is.na(z$author))) {
      suffix <- paste0(" ", z$author[i])
      if (endsWith(z$name[i], suffix))
        z$name[i] <- substr(z$name[i], 1, nchar(z$name[i]) - nchar(suffix))
    }
  }
  z$rank_raw <- z$rank
  z$rank <- rank_key(z$rank)
  z$key <- name_key(z$name)
  z$akey <- author_key(z$author)
  z$ipni <- ipni_key(z$ipni_raw)
  z$homotypic <- logical_flag(z$homotypic_raw)
  if (source == "WFO") {
    known <- !is.na(z$ipni_raw) & grepl("^(urn:lsid:ipni\\.org:names:|https?://(www\\.)?ipni\\.org/n/)",
                                       z$ipni_raw,ignore.case=TRUE)
    z$ipni[!known] <- NA_character_
  }
  z <- unique(z)
  if (anyNA(z$id) || anyDuplicated(z$id))
    stop(source, ": ID vuoti o righe discordanti per lo stesso ID nel backbone")
  z$parent_pos <- match(z$parent,z$id)
  z
}
make_index <- function(z) split(seq_len(nrow(z)), z$key)
resolve <- function(name, author, old_id, z, index, old_pos=NULL) {
  k <- name_key(name); a <- author_key(author)
  hits <- if (is.na(k)) integer() else index[[k]]
  if (is.null(hits)) hits <- integer()
  name_hits <- hits
  if (!is.na(a)) hits <- hits[!is.na(z$akey[hits]) & z$akey[hits] == a]
  old <- if(!is.null(old_pos)) old_pos else if (is.na(old_id)) NA_integer_ else match(old_id, z$id)
  old_check <- if (is.na(old_id)) "ASSENTE" else if (is.na(old)) "ID_NON_TROVATO" else
    if (old %in% hits) "COERENTE_CON_CANDIDATO" else "NON_CONFERMATO_DAL_NOME_AUTORE"
  reason <- if (is.na(k)) "NOME_MANCANTE" else if (!length(name_hits)) "NESSUN_NOME_ESATTO" else
    if (!length(hits)) "AUTORE_NON_CONFERMATO" else if (length(hits) > 1L) "AMBIGUO" else
      if (is.na(a)) "ESATTO_UNIVOCO_SENZA_AUTORE" else "ESATTO_NOME_AUTORE"
  list(pos = if (length(hits) == 1L) hits else NA_integer_, reason = reason,
       n = length(hits), old_check = old_check, old_pos = old,
       candidates = name_hits)
}
accepted <- function(pos, z) {
  seen <- integer(); kinds <- character()
  result <- function(p,reason) list(pos=p,reason=reason,
    path=if(length(seen)) paste(z$id[seen],collapse=" -> ") else NA_character_,
    steps=length(kinds),synonym_type=if(is.na(p)) "NON_RISOLTA" else if(!length(kinds))
      "ORIGINALE_ACCETTATO" else if(any(kinds=="ETEROTIPICA")) "ETEROTIPICA" else
      if(all(kinds=="OMOTIPICA")) "OMOTIPICA" else "NON_DOCUMENTATA")
  if (is.na(pos)) return(result(NA_integer_,"MATCH_NON_RISOLTO"))
  repeat {
    if (pos %in% seen) return(result(NA_integer_,"CICLO_ACCEPTED_ID"))
    seen <- c(seen, pos)
    status <- tolower(z$status[pos])
    if (!is.na(status) && status %in% c("accepted", "accepted name")) {
      if (!is.na(z$parent[pos]) && z$parent[pos] != z$id[pos])
        return(result(NA_integer_,"ACCEPTED_CON_PARENT_DISCORDANTE"))
      return(result(pos,"ACCETTATO"))
    }
    if (is.na(status) || !status %in% c("synonym", "homotypic synonym", "heterotypic synonym"))
      return(result(NA_integer_,"STATUS_NON_RISOLTO"))
    h <- if("homotypic" %in% names(z)) z$homotypic[pos] else NA
    kind <- if(status=="heterotypic synonym" || identical(h,FALSE)) "ETEROTIPICA" else
      if(status=="homotypic synonym" || isTRUE(h)) "OMOTIPICA" else "NON_DOCUMENTATA"
    if((status=="homotypic synonym" && identical(h,FALSE)) ||
       (status=="heterotypic synonym" && isTRUE(h))) kind <- "NON_DOCUMENTATA"
    kinds <- c(kinds,kind)
    parent <- if("parent_pos" %in% names(z)) z$parent_pos[pos] else match(z$parent[pos], z$id)
    if (is.na(parent)) return(result(NA_integer_,"ACCEPTED_ID_NON_TROVATO"))
    pos <- parent
  }
}
value <- function(z, pos, col) if (is.na(pos) || !col %in% names(z)) NA_character_ else z[[col]][pos]
fields <- function(prefix, result, z) {
  ac <- accepted(result$pos, z)
  out <- list(Match_Result = result$reason, Candidate_Count = result$n,
              Input_ID_Check = result$old_check,
              Input_ID_Name = value(z, result$old_pos, "name"),
              Input_ID_Author = value(z,result$old_pos,"author"),
              Input_ID_Rank = value(z,result$old_pos,"rank"),
              Input_ID_Accepted_ID = value(z,accepted(result$old_pos,z)$pos,"id"),
              Matched_ID = value(z, result$pos, "id"),
              Matched_Name = value(z, result$pos, "name"),
              Matched_Author = value(z, result$pos, "author"),
              Matched_Status = value(z, result$pos, "status"),
              Matched_Rank = value(z, result$pos, "rank"),
              Matched_Rank_Raw = value(z, result$pos, "rank_raw"),
              Matched_IPNI = value(z, result$pos, "ipni"),
              Matched_Homotypic_Raw=value(z,result$pos,"homotypic_raw"),
              Synonym_Type=ac$synonym_type,Accepted_Path_IDs=ac$path,Accepted_Path_Steps=ac$steps,
              Accepted_Result = ac$reason, Accepted_ID = value(z, ac$pos, "id"),
              Accepted_Name = value(z, ac$pos, "name"),
              Accepted_Rank = value(z, ac$pos, "rank"),
              Accepted_Rank_Raw = value(z, ac$pos, "rank_raw"),
              Accepted_Genus = value(z, ac$pos, "genus"),
              Accepted_Author = value(z, ac$pos, "author"),
              Accepted_Family = value(z, ac$pos, "family"),
              Accepted_Lifeform = value(z, ac$pos, "lifeform"),
              Accepted_IPNI = value(z, ac$pos, "ipni"))
  names(out) <- paste0(prefix, "_", names(out)); out
}
consensus_ipni <- function(ids) {
  ids <- unique(ids[!is.na(ids)])
  list(id = if (length(ids) == 1L) ids else NA_character_, conflict = length(ids) > 1L)
}
rank_key <- function(x) {
  x <- tolower(clean(x)); x <- sub(" +\\(.*$", "", x)
  map <- c(species="Species", sp="Species", subspecies="Subspecies", subsp="Subspecies",
           "subsp."="Subspecies", ssp="Subspecies", "ssp."="Subspecies",
           variety="Variety", varietas="Variety", "var."="Variety", var="Variety",
           form="Form", forma="Form", "f."="Form", f="Form",
           section="Section", sect="Section", "sect."="Section",
           genus="Genus", subgenus="Subgenus", family="Family",
           nothospecies="Nothospecies", nothosubspecies="Nothosubspecies",
           nothovariety="Nothovariety", nothovarietas="Nothovariety",
           nothoform="Nothoform", nothoforma="Nothoform", hybrid="Hybrid",
           gpe="Group", group="Group", unranked="Unranked")
  unname(map[x])
}
same <- function(a,b,normalizer=clean) {
  a <- normalizer(a); b <- normalizer(b)
  !is.na(a) && !is.na(b) && a == b
}
different <- function(a,b,normalizer=clean) {
  a <- normalizer(a); b <- normalizer(b)
  !is.na(a) && !is.na(b) && a != b
}
change_type <- function(old,new,normalizer=clean) {
  if (is.na(clean(new))) return("NON_VALUTABILE")
  if (is.na(clean(old))) return("INPUT_MANCANTE")
  if (identical(as.character(old),as.character(new))) return("IDENTICO")
  if (same(old,new,normalizer)) "SOLO_FORMATO" else "CAMBIO_SOSTANZIALE"
}
diagnose <- function(x, direct=NA_character_, input_rank=NA_character_) {
  get <- function(s,k) x[[paste0(s,"_",k)]]
  ci <- consensus_ipni(c(get("WCVP","Matched_IPNI"),get("WFO","Matched_IPNI"),direct))
  ai <- consensus_ipni(c(get("WCVP","Accepted_IPNI"),get("WFO","Accepted_IPNI")))
  both <- !is.na(get("WCVP","Accepted_ID")) && !is.na(get("WFO","Accepted_ID"))
  reasons <- character()
  if (ci$conflict) reasons <- c(reasons,"IPNI_NOME_DISCORDANTE")
  if (ai$conflict) reasons <- c(reasons,"IPNI_ACCETTATO_DISCORDANTE")
  if (different(get("WCVP","Matched_Rank"),get("WFO","Matched_Rank")))
    reasons <- c(reasons,"RANGO_NOME_DISCORDANTE")
  if (both) {
    if (different(get("WCVP","Accepted_Name"),get("WFO","Accepted_Name"),name_key))
      reasons <- c(reasons,"NOMI_ACCETTATI_DIVERSI")
    if (different(get("WCVP","Accepted_Author"),get("WFO","Accepted_Author"),author_key))
      reasons <- c(reasons,"AUTORI_ACCETTATI_DIVERSI")
    if (different(get("WCVP","Accepted_Rank"),get("WFO","Accepted_Rank")))
      reasons <- c(reasons,"RANGHI_ACCETTATI_DIVERSI")
    if (different(get("WCVP","Accepted_Family"),get("WFO","Accepted_Family")))
      reasons <- c(reasons,"FAMIGLIE_ACCETTATE_DIVERSE")
  }
  conflict <- length(reasons)>0L
  source <- if(conflict) NA_character_ else if(!is.na(get("WCVP","Accepted_ID"))) "WCVP" else
    if(!is.na(get("WFO","Accepted_ID"))) "WFO" else NA_character_
  nomen <- any(grepl("IPNI|AUTORI|RANGO_NOME", reasons))
  taxonomy <- any(grepl("NOMI_ACCETTATI|RANGHI_ACCETTATI|FAMIGLIE", reasons))
  category <- if(nomen && taxonomy) "CONFLITTO_MISTO" else if(nomen) "CONFLITTO_NOMENCLATURALE_DA_VERIFICARE" else
    if(taxonomy) "DIFFERENZA_TASSONOMICA_DA_VERIFICARE" else if(is.na(source)) "NON_RISOLTO" else "NESSUN_CONFLITTO_RILEVATO"
  list(source=source, reasons=if(length(reasons)) paste(reasons,collapse="; ") else NA_character_,
       category=category, conflict=conflict, ci=ci, ai=ai)
}
check_preserved <- function(input,result) {
  stopifnot(nrow(input)==nrow(result),
            identical(as.integer(result$record_key),seq_len(nrow(input))))
  for(c in names(input))
    if(!identical(as.character(input[[c]]),as.character(result[[paste0("INPUT_",c)]])))
      stop("Perdita, modifica o riordinamento input nella colonna: ",c)
  TRUE
}
compare_versions <- function(now,old) {
  now <- clean(now); old <- clean(old)
  keys <- unique(c(now[!is.na(now)],old[!is.na(old)]))
  a <- tabulate(match(now,keys),nbins=length(keys))
  b <- tabulate(match(old,keys),nbins=length(keys))
  data.frame(species_name=keys,occorrenze_input_attuale=a,occorrenze_output_precedente=b,
             differenza=a-b,stringsAsFactors=FALSE)
}

source_manifest <- function(files) {
  roles <- names(files)
  data.frame(ruolo=roles,file=normalizePath(unname(files),mustWork=TRUE),
    md5=unname(tools::md5sum(files)),bytes=as.numeric(file.info(files)$size),
    release=c(INPUT="FOTOGRAFIA_INPUT",WCVP=WCVP_RELEASE,WFO=WFO_RELEASE,
              IPNI="ESTRATTO_FORNITO",SCRIPT=SCRIPT_VERSION,PREVIOUS="OUTPUT_PRECEDENTE",
              REFERENCE="RIFERIMENTO_ESPERTO")[roles],
    url=c(INPUT=NA,WCVP=WCVP_DOWNLOAD_URL,WFO=WFO_DOWNLOAD_URL,IPNI=NA,SCRIPT=NA,
          PREVIOUS=NA,REFERENCE=NA)[roles],
    data_download=c(INPUT=NA,WCVP=WCVP_DOWNLOAD_DATE,WFO=WFO_DOWNLOAD_DATE,
                    IPNI=NA,SCRIPT=NA,PREVIOUS=NA,REFERENCE=NA)[roles],
    stringsAsFactors=FALSE,row.names=NULL)
}
assert_sources <- function(manifest) {
  current <- unname(tools::md5sum(manifest$file))
  if(anyNA(current) || !identical(current,manifest$md5))
    stop("Una fonte e' cambiata durante l'esecuzione. Nessun output finalizzato.")
  invisible(TRUE)
}
archive_sources <- function(manifest) {
  manifest$archivio <- NA_character_
  if(!ARCHIVE_SOURCES) return(manifest)
  if(!dir.exists(ARCHIVE_DIR) && !dir.create(ARCHIVE_DIR,recursive=TRUE))
    stop("Impossibile creare l'archivio fonti: ",ARCHIVE_DIR)
  for(i in seq_len(nrow(manifest))) {
    destination <- file.path(ARCHIVE_DIR,paste0(manifest$ruolo[i],"_",manifest$md5[i],"_",basename(manifest$file[i])))
    if(!file.exists(destination) && !file.copy(manifest$file[i],destination,overwrite=FALSE))
      stop("Copia della fonte non riuscita: ",manifest$ruolo[i])
    if(unname(tools::md5sum(destination))!=manifest$md5[i]) stop("Hash archivio discordante: ",destination)
    manifest$archivio[i] <- normalizePath(destination,mustWork=TRUE)
  }
  manifest
}
script_path <- function() {
  args <- commandArgs(trailingOnly=FALSE)
  found <- sub("^--file=","",args[grepl("^--file=",args)])
  if(length(found) && file.exists(found[1L])) return(normalizePath(found[1L]))
  for(f in rev(sys.frames())) if(!is.null(f$ofile) && file.exists(f$ofile))
    return(normalizePath(f$ofile))
  NA_character_
}

validation_tables <- function(full,input_hash) {
  n <- VALIDATION_SAMPLE_N
  if(length(n)!=1L || is.na(n) || n<0L || n!=as.integer(n)) stop("VALIDATION_SAMPLE_N non valido")
  if(length(VALIDATION_SEED)!=1L || is.na(VALIDATION_SEED)) stop("VALIDATION_SEED non valido")
  pool <- which(!full$Review_Required & !is.na(full$Final_Name))
  previous_kind <- RNGkind()
  had_seed <- exists(".Random.seed",.GlobalEnv,inherits=FALSE)
  if(had_seed) previous_seed <- get(".Random.seed",.GlobalEnv)
  on.exit({
    do.call(RNGkind,as.list(previous_kind))
    if(had_seed) assign(".Random.seed",previous_seed,.GlobalEnv) else
      if(exists(".Random.seed",.GlobalEnv,inherits=FALSE)) rm(".Random.seed",envir=.GlobalEnv)
  },add=TRUE)
  set.seed(VALIDATION_SEED,kind="Mersenne-Twister",normal.kind="Inversion",sample.kind="Rejection")
  chosen <- if(length(pool) && n>0L) sort(pool[sample.int(length(pool),min(n,length(pool)))]) else integer()
  template <- function(idx,group) data.frame(
    input_md5=rep(input_hash,length(idx)),record_key=full$record_key[idx],
    input_excel_row=full$input_excel_row[idx],species_name=full$INPUT_species_name[idx],
    gruppo=rep(group,length(idx)),seed=rep(VALIDATION_SEED,length(idx)),
    popolazione=rep(length(pool),length(idx)),nome_proposto=full$Final_Name[idx],
    autore_proposto=full$Final_Author[idx],rango_proposto=full$Final_Rank[idx],
    esito_esperto=rep(NA_character_,length(idx)),nome_riferimento=rep(NA_character_,length(idx)),
    autore_riferimento=rep(NA_character_,length(idx)),rango_riferimento=rep(NA_character_,length(idx)),
    riferimento=rep(NA_character_,length(idx)),revisore=rep(NA_character_,length(idx)),
    data_revisione=rep(NA_character_,length(idx)),note=rep(NA_character_,length(idx)),stringsAsFactors=FALSE)
  random <- template(chosen,"CASUALE_SENZA_FLAG")
  targeted <- template(which(full$Review_Required),"REVISIONE_MIRATA")
  list(Campione_validazione=random,Revisione_esperta=rbind(random,targeted))
}
validation_metrics <- function(full,sample,hash) {
  empty <- data.frame(stato="NON_ESEGUITA: compilare la revisione indipendente; copertura != accuratezza")
  if(is.na(VALIDATION_REFERENCE)) return(empty)
  ref <- as.data.frame(readr::read_csv(VALIDATION_REFERENCE,col_types=readr::cols(.default="c"),show_col_types=FALSE))
  require_cols(ref,c("input_md5","record_key","species_name","esito_esperto","riferimento","revisore"),"Revisione indipendente")
  if(anyNA(ref$record_key) || anyDuplicated(ref$record_key)) stop("Chiavi vuote/duplicate nella revisione")
  idx <- match(ref$record_key,as.character(full$record_key))
  if(anyNA(idx) || anyNA(ref$input_md5) || any(ref$input_md5!=hash) ||
     anyNA(ref$species_name) || any(ref$species_name!=full$INPUT_species_name[idx]))
    stop("Revisione non riferita a questa fotografia input")
  ref$esito_esperto <- toupper(clean(ref$esito_esperto))
  allowed <- c("CORRETTO","ERRATO","NON_VALUTABILE")
  if(any(!is.na(ref$esito_esperto) & !ref$esito_esperto %in% allowed))
    stop("Esito esperto ammesso: CORRETTO, ERRATO, NON_VALUTABILE o vuoto")
  documented <- !is.na(clean(ref$riferimento)) & !is.na(clean(ref$revisore))
  chosen <- match(as.character(sample$record_key),ref$record_key)
  observed <- ref$esito_esperto[chosen]; docs <- documented[chosen]
  assessed <- !is.na(observed) & !is.na(docs) & docs & observed %in% c("CORRETTO","ERRATO")
  total <- sum(assessed); correct <- sum(observed[assessed]=="CORRETTO")
  complete <- nrow(sample)>0L && total==nrow(sample)
  ci <- if(complete) stats::binom.test(correct,total,conf.level=0.95)$conf.int else c(NA_real_,NA_real_)
  data.frame(stato=if(complete) "CAMPIONE_CASUALE_COMPLETATO" else "CAMPIONE_INCOMPLETO_NESSUNA_STIMA_GLOBALE",
    popolazione=if(nrow(sample)) sample$popolazione[1L] else sum(!full$Review_Required & !is.na(full$Final_Name)),
    campionati=nrow(sample),valutati_documentati=total,corretti=correct,errati=total-correct,
    precisione_campione=if(complete) correct/total else NA_real_,
    IC95_binomiale_inferiore=ci[1L],IC95_binomiale_superiore=ci[2L],
    limite="Solo record senza flag; IC binomiale, non correzione per popolazione finita; nessuna stima di recall")
}

compare_rwcvp <- function(dat,full,wcvp_raw) {
  if(!RUN_RWCVP_COMPARISON) return(data.frame(stato="NON_ESEGUITO: RUN_RWCVP_COMPARISON=FALSE"))
  if(!requireNamespace("rWCVP",quietly=TRUE)) stop("Confronto richiesto: installare rWCVP")
  names(wcvp_raw) <- tolower(trimws(names(wcvp_raw)))
  wcvp_raw$plant_name_id <- wcvp_key(wcvp_raw$plant_name_id)
  if(!"homotypic_synonym" %in% names(wcvp_raw)) wcvp_raw$homotypic_synonym <- NA
  q <- data.frame(record_key=full$record_key,name=dat$parsed_name,author=dat$parsed_author)
  q$name[full$Input_Parse_Check!="RICOSTRUZIONE_COHERENTE"] <- NA_character_
  matches <- list()
  for(has_author in c(TRUE,FALSE)) {
    sel <- !is.na(q$name) & (!is.na(clean(q$author))==has_author)
    if(!any(sel)) next
    matches[[length(matches)+1L]] <- as.data.frame(rWCVP::wcvp_match_exact(
      names_df=q[sel,,drop=FALSE],wcvp_names=wcvp_raw,name_col="name",
      author_col=if(has_author) "author" else NULL,id_col="record_key"))
  }
  out <- data.frame(record_key=full$record_key,v6_matched_id=full$WCVP_Matched_ID,
    rwcvp_candidate_ids=NA_character_,rwcvp_single_id=NA_character_,
    confronto="NESSUN_MATCH_RWCVP",versione=as.character(utils::packageVersion("rWCVP")))
  for(m in matches) {
    require_cols(m,c("record_key","wcvp_id"),"Output rWCVP: schema non supportato")
    groups <- split(seq_len(nrow(m)),as.character(m$record_key))
    for(k in names(groups)) {
      i <- match(k,as.character(out$record_key))
      ids <- unique(na.omit(wcvp_key(m$wcvp_id[groups[[k]]])))
      if(!length(ids)) next
      out$rwcvp_candidate_ids[i] <- paste(sort(ids),collapse=";")
      if(length(ids)>1L) { out$confronto[i] <- "MULTIPLO_DA_REVISIONARE"; next }
      out$rwcvp_single_id[i] <- ids
      out$confronto[i] <- if(is.na(out$v6_matched_id[i])) "SOLO_RWCVP" else
        if(out$v6_matched_id[i]==ids) "CONCORDE" else "DIVERGENTE"
    }
  }
  out$confronto[out$confronto=="NESSUN_MATCH_RWCVP" & !is.na(out$v6_matched_id)] <- "SOLO_V6"
  out
}

self_tests <- function() {
  z <- data.frame(id=c("1","2","3","4"),name=c("A a","B b","C c","C c"),
                  author=c("L.","L.","L.","Mill."),status=c("Accepted","Synonym","Accepted","Accepted"),
                  parent=c(NA,"1",NA,NA),key=c("A a","B b","C c","C c"),
                  akey=c("L.","L.","L.","Mill."),stringsAsFactors=FALSE)
  ix <- make_index(z)
  stopifnot(resolve("A a","L.","2",z,ix)$pos==1L,
            is.na(resolve("Missing name",NA,"1",z,ix)$pos),
            is.na(resolve("C c",NA,"3",z,ix)$pos),
            resolve("C c","Mill.","3",z,ix)$pos==4L,
            is.na(resolve("A a","Other",NA,z,ix)$pos),
            accepted(2L,z)$pos==1L,is.na(ipni_key("2294-02-01")),
            ipni_key("urn:lsid:ipni.org:names:2294-2")=="2294-2",
            is.na(consensus_ipni(c("1-1","2-1"))$id),
            rank_key("forma")=="Form",rank_key("subsp.")=="Subspecies",
            is.na(rank_key("unknown code")),
            change_type("A x b","A × b",name_key)=="SOLO_FORMATO")
  z$parent[2] <- "2"; stopifnot(is.na(accepted(2L,z)$pos))
  sample <- data.frame(species_name=c("A a",NA,"A a"),row_id=c("1","2","3"))
  out <- sample; names(out) <- paste0("INPUT_",names(out)); out$record_key <- 1:3
  stopifnot(check_preserved(sample,out))
  bad <- out[c(1,3),]; stopifnot(inherits(try(check_preserved(sample,bad),silent=TRUE),"try-error"))
  cmp <- compare_versions(c("A","A","B"),c("A","C"))
  stopifnot(sum(cmp$differenza)==1L,cmp$differenza[cmp$species_name=="A"]==1L)
  x <- list(WCVP_Matched_IPNI="1-1",WFO_Matched_IPNI="1-1",
            WCVP_Accepted_IPNI="2-1",WFO_Accepted_IPNI="2-1",
            WCVP_Accepted_ID="1",WFO_Accepted_ID="wfo-0000000001",
            WCVP_Matched_Rank="Species",WFO_Matched_Rank="Species",
            WCVP_Accepted_Name="A a",WFO_Accepted_Name="A a",
            WCVP_Accepted_Author="A. B.",WFO_Accepted_Author="A.B.",
            WCVP_Accepted_Rank="Species",WFO_Accepted_Rank="Species",
            WCVP_Accepted_Family="F",WFO_Accepted_Family="F")
  stopifnot(!diagnose(x)$conflict)
  x$WFO_Matched_IPNI <- "99-1"; stopifnot(is.na(diagnose(x)$source))
  x$WFO_Matched_IPNI <- "1-1"; x$WFO_Accepted_Name <- "B b"
  stopifnot(diagnose(x)$category=="DIFFERENZA_TASSONOMICA_DA_VERIFICARE")
  fixture <- data.frame(WCVP_ID=c("401143.0","401149","bad",NA),
    wcvp_id=c("401143", "999",NA,NA),WFO_ID=c("wfo-0000855692",NA,NA,NA),
    IPNI=c("2294-2","urn:lsid:ipni.org:names:2332-2","143939.0",NA),
    ipni_id=c("2294-2",NA,NA,NA),stringsAsFactors=FALSE)
  ids <- input_ids(fixture,date_rows=3L)
  stopifnot(ids$WCVP$id[1L]=="401143",ids$WCVP$status[1L]=="ALIAS_CONCORDANTI",
    ids$WCVP$status[2L]=="CONFLITTO_ALIAS",is.na(ids$WCVP$id[2L]),
    ids$WCVP$status[3L]=="FORMATO_NON_VALIDO",ids$WCVP$status[4L]=="ASSENTE",
    ids$IPNI$id[2L]=="2332-2",ids$IPNI$status[3L]=="CELLA_DATA_EXCEL",
    is.na(ids$IPNI$id[3L]),is.na(wcvp_key("4.01e5")),is.na(wfo_key("not-an-id")))
  stopifnot(resolve("A a","L.","2",z,ix)$old_check=="NON_CONFERMATO_DAL_NOME_AUTORE")
  z$parent[2L] <- "1"; z$homotypic <- c(NA,TRUE,NA,NA)
  stopifnot(accepted(2L,z)$synonym_type=="OMOTIPICA")
  z$homotypic[2L] <- FALSE; stopifnot(accepted(2L,z)$synonym_type=="ETEROTIPICA")
  z$homotypic[2L] <- NA; stopifnot(accepted(2L,z)$synonym_type=="NON_DOCUMENTATA")
  z$parent[2L] <- "99"; stopifnot(accepted(2L,z)$reason=="ACCEPTED_ID_NON_TROVATO")
  f <- data.frame(record_key=1:5,input_excel_row=2:6,INPUT_species_name=paste("A",1:5),
    Final_Name=paste("A",1:5),Final_Author="L.",Final_Rank="Species",
    Review_Required=c(TRUE,TRUE,TRUE,TRUE,FALSE))
  vt <- validation_tables(f,"hash_test")
  stopifnot(identical(vt$Campione_validazione$record_key,5L),nrow(vt$Revisione_esperta)==5L,
    identical(vt,validation_tables(f,"hash_test")))
  f$Review_Required <- TRUE
  stopifnot(nrow(validation_tables(f,"hash_test")$Campione_validazione)==0L)
  message("Test interni superati: matching, alias/ID, sinonimie, ranghi, conservazione e campionamento.")
}

main <- function() {
  for (p in c("readxl","readr","openxlsx"))
    if(!requireNamespace(p,quietly=TRUE)) stop("Installare il pacchetto: ",p)
  self_tests()
  files <- c(INPUT=INPUT,WCVP=WCVP_FILE,WFO=WFO_FILE,
             if(!is.na(IPNI_FILE)) c(IPNI=IPNI_FILE),
             if(!is.na(PREVIOUS_OUTPUT) && file.exists(PREVIOUS_OUTPUT)) c(PREVIOUS=PREVIOUS_OUTPUT),
             if(!is.na(VALIDATION_REFERENCE)) c(REFERENCE=VALIDATION_REFERENCE))
  own_script <- script_path()
  if(!is.na(own_script)) files <- c(files,SCRIPT=own_script)
  if(any(!file.exists(files))) stop("File mancanti:\n",paste(files[!file.exists(files)],collapse="\n"))
  if(file.exists(OUTPUT)) stop("Output gia' presente. Cambiare OUTPUT; nessun file sovrascritto.")
  if(!dir.exists(dirname(OUTPUT))) stop("Cartella output inesistente: ",dirname(OUTPUT))
  provenance_complete <- all(!is.na(clean(c(WCVP_RELEASE,WFO_RELEASE,WCVP_DOWNLOAD_URL,WFO_DOWNLOAD_URL))))
  if(!provenance_complete) {
    msg <- "Release/URL dei backbone incompleti: riempire i metadati reali; l'archivio hash non attribuisce una release pubblica."
    if(REQUIRE_RELEASE_METADATA) stop(msg) else warning(msg,call.=FALSE)
  }
  manifest <- archive_sources(source_manifest(files))
  input_hash <- manifest$md5[manifest$ruolo=="INPUT"]
  dat <- as.data.frame(readxl::read_excel(INPUT,sheet=SHEET,col_types="text",
                                          .name_repair="minimal"),stringsAsFactors=FALSE)
  names(dat) <- trimws(names(dat))
  if(anyDuplicated(names(dat)) || any(is.na(names(dat)) | names(dat)==""))
    stop("Intestazioni duplicate o vuote: correggere l'input")
  require_cols(dat,c("row_id","species_name","infra_rank","parsed_name","parsed_author"),"Input")
  if(!nrow(dat)) stop("Input vuoto")
  comparison <- data.frame(note="Output precedente non disponibile")
  if(!is.na(PREVIOUS_OUTPUT) && file.exists(PREVIOUS_OUTPUT)) {
    prev <- readxl::read_excel(PREVIOUS_OUTPUT,sheet="Risultati",col_types="text")
    require_cols(prev,"INPUT_species_name","Output precedente")
    comparison <- compare_versions(dat$species_name,prev$INPUT_species_name)
    message("Differenze rispetto all'output precedente:")
    print(comparison[comparison$differenza!=0,,drop=FALSE],row.names=FALSE)
  }
  message("Input: ",normalizePath(INPUT)," | foglio: ",SHEET," | righe lette: ",nrow(dat),
          " | MD5: ",input_hash)
  if(length(EXPECTED_RECORDS)!=1L || is.na(EXPECTED_RECORDS) || EXPECTED_RECORDS<1L)
    stop("EXPECTED_RECORDS deve essere un intero positivo verificato")
  if(nrow(dat)!=EXPECTED_RECORDS)
    stop("VERSIONE INPUT NON ATTESA: lette ",nrow(dat)," righe, attese ",EXPECTED_RECORDS,
         ". Nessuna riconciliazione eseguita. Controllare file, foglio e salvataggio aggiornato;",
         " non cambiare il numero atteso soltanto per aggirare questo controllo.")
  ids <- input_ids(dat,excel_ipni_dates(INPUT,SHEET,dat))
  input_family <- column(dat,"family")
  input_lifeform <- column(dat,"lifeform")
  wcvp_raw <- as.data.frame(readr::read_delim(WCVP_FILE,delim=WCVP_DELIM,
                                                    col_types=readr::cols(.default="c"),show_col_types=FALSE))
  wc <- standardize(wcvp_raw,"WCVP")
  if(!RUN_RWCVP_COMPARISON) wcvp_raw <- NULL
  wf <- standardize(as.data.frame(readr::read_delim(WFO_FILE,delim=WFO_DELIM,
                                                    col_types=readr::cols(.default="c"),show_col_types=FALSE)),"WFO")
  ip <- data.frame(id=character(),name=character(),author=character(),key=character(),akey=character())
  if(!is.na(IPNI_FILE)) {
    ip <- as.data.frame(readr::read_csv(IPNI_FILE,col_types=readr::cols(.default="c"),show_col_types=FALSE))
    require_cols(ip,c("name","author","ipni_id"),"IPNI")
    ip <- unique(data.frame(id=ipni_key(ip$ipni_id),name=clean(ip$name),author=clean(ip$author),
                            key=name_key(ip$name),akey=author_key(ip$author)))
    if(anyNA(ip$id) || anyDuplicated(ip$id)) stop("Estratto IPNI con ID invalidi o discordanti")
  }
  indexes <- list(make_index(wc),make_index(wf),make_index(ip))
  old_positions <- list(WCVP=match(ids$WCVP$id,wc$id),WFO=match(ids$WFO$id,wf$id),
                        IPNI=match(ids$IPNI$id,ip$id))
  results <- vector("list",nrow(dat)); candidates <- list()
  for(i in seq_len(nrow(dat))) {
    original <- name_key(dat$species_name[i]); parsed <- name_key(dat$parsed_name[i])
    auth <- clean(dat$parsed_author[i]); irank <- rank_key(dat$infra_rank[i])
    rebuilt <- if(is.na(parsed)) NA_character_ else name_key(paste(parsed,if(is.na(auth)) "" else auth))
    input_ok <- same(original,rebuilt,name_key)
    query <- if(input_ok) parsed else NA_character_
    a <- resolve(query,auth,ids$WCVP$id[i],wc,indexes[[1]],old_positions$WCVP[i])
    b <- resolve(query,auth,ids$WFO$id[i],wf,indexes[[2]],old_positions$WFO[i])
    p <- resolve(query,auth,ids$IPNI$id[i],ip,indexes[[3]],old_positions$IPNI[i])
    for(s in c("WCVP","WFO")) {
      rr <- if(s=="WCVP") a else b
      z <- if(s=="WCVP") wc else wf
      if(rr$old_check=="NON_CONFERMATO_DAL_NOME_AUTORE") {
        target <- accepted(rr$pos,z)$pos; old_target <- accepted(rr$old_pos,z)$pos
        if(!is.na(target) && identical(target,old_target))
          rr$old_check <- "STESSO_ACCETTATO_MA_NOME_ORIGINALE_DIVERSO"
      }
      if(!ids[[s]]$status[i] %in% c("ASSENTE","LETTO","ALIAS_CONCORDANTI"))
        rr$old_check <- ids[[s]]$status[i]
      if(s=="WCVP") a <- rr else b <- rr
    }
    x <- c(list(record_key=i,input_excel_row=i+1L),fields("WCVP",a,wc),fields("WFO",b,wf))
    for(s in c("WCVP","WFO","IPNI")) {
      x[[paste0("Input_",s,"_Raw")]] <- ids[[s]]$raw[i]
      x[[paste0("Input_",s,"_Normalized")]] <- ids[[s]]$id[i]
      x[[paste0("Input_",s,"_Columns")]] <- ids[[s]]$columns[i]
      x[[paste0("Input_",s,"_Read_Check")]] <- ids[[s]]$status[i]
    }
    x$Input_Parse_Check <- if(input_ok) "RICOSTRUZIONE_COHERENTE" else "PARSING_DA_REVISIONARE"
    direct <- value(ip,p$pos,"id"); dx <- diagnose(x,direct,irank)
    x$Conflict_Class <- dx$category; x$Conflict_Details <- dx$reasons
    x$IPNI_Direct_ID <- direct
    x$IPNI_Direct_Result <- if(is.na(IPNI_FILE)) "FONTE_NON_FORNITA" else p$reason
    x$IPNI_ID <- dx$ci$id
    x$IPNI_Check <- if(dx$ci$conflict) "CONFLITTO_FONTI" else if(is.na(dx$ci$id)) "NON_CONFERMATO" else
      if(!is.na(direct)) "RISCONTRO_ESTRATTO_IPNI" else "RIFERIMENTO_DA_BACKBONE"
    old_ipni <- ids$IPNI$id[i]
    x$Input_IPNI_Check <- if(!ids$IPNI$status[i] %in% c("LETTO","ALIAS_CONCORDANTI")) ids$IPNI$status[i] else
      if(is.na(dx$ci$id)) "NON_VERIFICABILE" else if(old_ipni==dx$ci$id) "COERENTE" else "DIVERSO_DAL_RISCONTRO"
    x$Source_Used <- dx$source
    x$Reconciliation <- if(dx$conflict) "CONFLITTO_DA_REVISIONARE" else if(is.na(dx$source))
      "NESSUN_ACCETTATO_CONFERMATO" else "ACCETTATO_CONFERMATO_NEL_BACKBONE"
    for(c in c("Name","Author","Rank","Rank_Raw","Genus","Family","Lifeform"))
      x[[paste0("Final_",c)]] <- if(is.na(dx$source)) NA_character_ else x[[paste0(dx$source,"_Accepted_",c)]]
    x$Final_Hybrid_Marker <- if(is.na(x$Final_Name)) NA else
      grepl("×",x$Final_Name,fixed=TRUE) || (!is.na(x$Final_Rank) && startsWith(x$Final_Rank,"Notho"))
    x$Final_WCVP_ID <- if(is.na(dx$source)) NA_character_ else x$WCVP_Accepted_ID
    x$Final_WFO_ID <- if(is.na(dx$source)) NA_character_ else x$WFO_Accepted_ID
    x$IPNI_ID_Accepted <- if(is.na(dx$source)) NA_character_ else dx$ai$id
    x$Name_Change <- change_type(dat$parsed_name[i],x$Final_Name,name_key)
    x$Author_Change <- change_type(auth,x$Final_Author,author_key)
    x$Rank_Change <- change_type(dat$infra_rank[i],x$Final_Rank,rank_key)
    x$Input_Rank_Check <- if(is.na(irank)) "RANGO_INPUT_NON_RICONOSCIUTO" else
      if(irank=="Hybrid") "IBRIDO_NON_E_UN_RANGO" else {
        ranks <- unique(na.omit(c(x$WCVP_Matched_Rank,x$WFO_Matched_Rank)))
        if(!length(ranks)) "NON_VERIFICABILE" else if(any(ranks!=irank)) "DIVERSO_DAL_RANGO_DEL_NOME" else "COERENTE"
      }
    x$Family_Check <- if(is.na(x$Final_Family) || is.na(input_family[i])) NA else
      input_family[i]!=x$Final_Family
    x$Lifeform_Check <- if(is.na(x$Final_Lifeform) || is.na(input_lifeform[i])) NA else
      input_lifeform[i]!=x$Final_Lifeform
    x$Final_Synonym_Type <- if(is.na(dx$source)) "NON_RISOLTA" else x[[paste0(dx$source,"_Synonym_Type")]]
    x$Attribute_Migration_Action <- if(is.na(dx$source)) "NON_ASSOCIARE_DATI_BIOLOGICI" else
      if(x$Final_Synonym_Type %in% c("ETEROTIPICA","NON_DOCUMENTATA") ||
         x$Rank_Change=="CAMBIO_SOSTANZIALE" || x$Input_Rank_Check!="COERENTE")
        "VERIFICARE_CIRCOSCRIZIONE_E_RANGO" else "VERIFICARE_AMBITO_E_FONTE_DEL_DATO"
    x$Transfer_Original_IDs <- input_ok && !dx$conflict && (!is.na(a$pos) || !is.na(b$pos) || !is.na(p$pos))
    x$Migration_Action <- if(is.na(dx$source)) "NON_TRASFERIRE_ACCETTATO" else
      if(is.na(x$Final_Rank) || x$Input_Rank_Check!="COERENTE" ||
         x$Name_Change=="CAMBIO_SOSTANZIALE" || x$Rank_Change=="CAMBIO_SOSTANZIALE" ||
         x$Author_Change=="CAMBIO_SOSTANZIALE") "REVISIONARE_NOME_AUTORE_RANGO" else "COERENTE_SENZA_CAMBIO_SOSTANZIALE"
    review <- character()
    if(x$Migration_Action!="COERENTE_SENZA_CAMBIO_SOSTANZIALE") review <- c(review,x$Migration_Action)
    if(x$IPNI_Check %in% c("NON_CONFERMATO","CONFLITTO_FONTI")) review <- c(review,paste0("IPNI_",x$IPNI_Check))
    if(isTRUE(x$Family_Check)) review <- c(review,"FAMIGLIA_INPUT_DISCORDANTE")
    if(isTRUE(x$Lifeform_Check)) review <- c(review,"LIFEFORM_INPUT_DISCORDANTE")
    for(s in c("WCVP","WFO")) {
      state <- x[[paste0(s,"_Input_ID_Check")]]
      if(!state %in% c("ASSENTE","COERENTE_CON_CANDIDATO")) review <- c(review,paste0(s,"_",state))
    }
    if(!x$Input_IPNI_Check %in% c("ASSENTE","COERENTE")) review <- c(review,paste0("IPNI_INPUT_",x$Input_IPNI_Check))
    if(x$Final_Synonym_Type %in% c("ETEROTIPICA","NON_DOCUMENTATA"))
      review <- c(review,paste0("SINONIMIA_",x$Final_Synonym_Type))
    x$Review_Required <- length(review)>0L
    x$Review_Reasons <- if(length(review)) paste(unique(review),collapse="; ") else NA_character_
    results[[i]] <- as.data.frame(x,stringsAsFactors=FALSE)
    for(j in 1:3) {
      rr <- list(a,b,p)[[j]]; zz <- list(wc,wf,ip)[[j]]
      if(length(rr$candidates)) candidates[[length(candidates)+1L]] <- data.frame(
        record_key=i,source=c("WCVP","WFO","IPNI")[[j]],candidate_id=zz$id[rr$candidates],
        candidate_name=zz$name[rr$candidates],candidate_author=zz$author[rr$candidates],result=rr$reason)
    }
    if(i %% 500L==0L) message("Elaborati ",i," / ",nrow(dat)," record")
  }
  out <- do.call(rbind,results)
  preserved <- dat; names(preserved) <- paste0("INPUT_",names(preserved))
  full <- cbind(preserved,out); check_preserved(dat,full)
  assert_sources(manifest)
  validation <- validation_tables(full,input_hash)
  metrics <- validation_metrics(full,validation$Campione_validazione,input_hash)
  benchmark <- compare_rwcvp(dat,full,wcvp_raw)
  transfer <- data.frame(record_key=full$record_key,input_excel_row=full$input_excel_row,
                         row_id_originale=dat$row_id,species_name_originale=dat$species_name,
                         parsed_name_originale=dat$parsed_name,parsed_author_originale=dat$parsed_author,
                         infra_rank_originale=dat$infra_rank,IDs_nome_trasferibili=full$Transfer_Original_IDs,
                         wcvp_id_nome=ifelse(full$Transfer_Original_IDs,full$WCVP_Matched_ID,NA_character_),
                         wfo_id_nome=ifelse(full$Transfer_Original_IDs,full$WFO_Matched_ID,NA_character_),
                         ipni_id_nome=ifelse(full$Transfer_Original_IDs,full$IPNI_ID,NA_character_),
                         accepted_name=full$Final_Name,accepted_author=full$Final_Author,accepted_rank=full$Final_Rank,
                         accepted_rank_raw=full$Final_Rank_Raw,accepted_family=full$Final_Family,
                         accepted_lifeform=full$Final_Lifeform,wcvp_accepted_id=full$Final_WCVP_ID,
                         wfo_accepted_id=full$Final_WFO_ID,ipni_accepted_id=full$IPNI_ID_Accepted,
                         azione_migrazione=full$Migration_Action,esito=full$Reconciliation,
                         revisione_richiesta=full$Review_Required,classe_conflitto=full$Conflict_Class,
                         motivo_conflitto=full$Conflict_Details,fonte=full$Source_Used,stringsAsFactors=FALSE)
  transfer$motivi_revisione <- full$Review_Reasons
  transfer$tipo_sinonimia <- full$Final_Synonym_Type
  transfer$azione_dati_biologici <- full$Attribute_Migration_Action
  dup <- list()
  for(c in c("WCVP_Matched_ID","WFO_Matched_ID","Final_WCVP_ID","Final_WFO_ID","IPNI_ID")) {
    v <- full[[c]]; sel <- !is.na(v) & (duplicated(v) | duplicated(v,fromLast=TRUE))
    if(any(sel)) dup[[length(dup)+1L]] <- data.frame(record_key=full$record_key[sel],
                                                     input_name=full$INPUT_species_name[sel],field=c,id=v[sel])
  }
  status <- as.data.frame(table(full$Reconciliation),stringsAsFactors=FALSE)
  names(status) <- c("esito","record")
  counts <- data.frame(controllo=c("Record attesi","Righe input lette","Righe risultati",
                                   "Righe trasferimento","Righe da revisionare","Record con nome input vuoto",
                                   "ID input duplicati (occorrenze successive)","Record con nome accettato diverso sostanzialmente"),
                       valore=c(EXPECTED_RECORDS,nrow(dat),nrow(full),nrow(transfer),sum(full$Review_Required),
                                sum(is.na(clean(dat$species_name))),sum(duplicated(dat$row_id)),
                                sum(full$Name_Change=="CAMBIO_SOSTANZIALE")))
  counts <- rbind(counts,data.frame(controllo=c("ID WCVP precedenti normalizzati",
    "ID WFO precedenti normalizzati","ID IPNI precedenti normalizzati",
    "Celle IPNI di tipo data Excel","Conflitti fra alias ID (record/fonte)",
    "Famiglie iniziali discordanti dal risultato finale","Record senza flag di revisione",
    "Campione casuale estratto","Copertura nomi finali (percentuale, NON accuratezza)"),
    valore=c(sum(!is.na(ids$WCVP$id)),sum(!is.na(ids$WFO$id)),sum(!is.na(ids$IPNI$id)),
      sum(ids$IPNI$status=="CELLA_DATA_EXCEL"),sum(vapply(ids,function(z) sum(z$status=="CONFLITTO_ALIAS"),integer(1))),
      sum(full$Family_Check,na.rm=TRUE),sum(!full$Review_Required),
      nrow(validation$Campione_validazione),100*mean(!is.na(full$Final_Name)))))
  manifest$run_time <- format(Sys.time(),"%Y-%m-%d %H:%M:%S %Z")
  manifest$metadati_release <- if(provenance_complete) "DOCUMENTATI" else "INCOMPLETI_DA_DOCUMENTARE"
  notes <- data.frame(note=c(
    "Trasferimento, Risultati: tutte le righe input, nello stesso ordine; nessun distinct/filter dell'anagrafica.",
    "Non copiare per posizione verso un'altra versione. record_key vale solo per questa fotografia dell'input.",
    "Il programma non scarica il Drive: salvare prima il file aggiornato nel percorso INPUT.",
    "INPUT_* e nomi originali sono provenienza, non dati gia' validati.",
    "wcvp_id_nome/wfo_id_nome/ipni_id_nome riguardano il nome originale, non il taxon accettato.",
    "accepted_* e ID accettati sono proposte in colonne separate: migrazione nome/autore/rango come insieme.",
    "Cambi_Nome_Rango comprende anche normalizzazioni di formato e nomi mancanti: vedere le etichette.",
    "Nome accettato presente non implica IPNI disponibile. Nessun ID viene inventato o derivato da una data.",
    "Le categorie di conflitto sono diagnosi automatiche da verificare, non verdetti sulla correttezza delle fonti.",
    "Autori: normalizzati solo gli spazi. Nomi: normalizzati spazi e x ibrida; nessun fuzzy.",
    "La stringa Hybrid non e' un rango: resta da revisionare; Final_Hybrid_Marker e' separato.",
    "Final_Rank deriva dal backbone accettato, non dal parsing; valore grezzo conservato.",
    "Rango non riconosciuto o mancante blocca migrazione automatica, non cancella il record.",
    "Risultati distinti delle fonti restano nell'audit anche se il consolidato e' vuoto; WFO e WCVP condividono dati.",
    "IPNI_ID riguarda il nome trovato; IPNI_ID_Accepted il nome accettato: non sono intercambiabili.",
    "IPNI da backbone non significa verifica live. IPNI_FILE opzionale richiede un estratto indipendente documentato.",
    "Vuoti: non confermato nelle fonti fornite, non prova di inesistenza del taxon.",
    "Non riempire i vuoti con vecchi ID non verificati. ID ripetuti non sono automaticamente errori.",
    "v6: alias WCVP_ID/wcvp_id, WFO_ID/wfo_id, IPNI/ipni_id riconciliati senza modificare INPUT_*.",
    "Alias discordanti, formati invalidi e celle IPNI di tipo data richiedono revisione; nessun ID inventato da date.",
    "Le copie in archivio sono identificate da MD5; l'hash non rivela la release pubblica.",
    "La sinonimia omotipica/eterotipica descrive il percorso documentato nel backbone selezionato.",
    "Questo output NON trasferisce automaticamente commestibilita', assessment IUCN o attributi biologici.",
    "Campione_validazione e' casuale fra record senza flag; Revisione_esperta include anche i casi mirati.",
    "Revisione: esito_esperto CORRETTO/ERRATO/NON_VALUTABILE, con riferimento e revisore. Non accettare ciecamente la proposta.",
    "Il CSV di riferimento richiede input_md5, record_key e species_name esatti; non aggiorna i risultati automaticamente.",
    "Metriche: stima di precisione solo per campione casuale completamente valutato; copertura non e' accuratezza.",
    "Confronto_rWCVP e' un confronto software su copia locale, non una verifica tassonomica indipendente.",
    paste("Script:",SCRIPT_VERSION),paste("Campione: seed",VALIDATION_SEED,"; N richiesto",VALIDATION_SAMPLE_N),
    "Riferimenti: Brown et al. 2023 doi:10.1111/nph.18919; Kindt 2020 doi:10.1002/aps3.11388.",
    paste("WCVP release:",WCVP_RELEASE),paste("WFO release:",WFO_RELEASE),
    paste("Foglio input:",SHEET),paste("R:",R.version.string),
    vapply(c("readxl","readr","openxlsx"),function(p) paste(p,utils::packageVersion(p)),character(1))))
  changed <- full$Name_Change!="IDENTICO" | full$Rank_Change!="IDENTICO" | full$Author_Change!="IDENTICO"
  changed <- changed & !is.na(full$Final_Name)
  alias_audit <- do.call(rbind,lapply(names(ids),function(s) data.frame(
    record_key=full$record_key,source=s,ids[[s]],stringsAsFactors=FALSE)))
  tables <- list(Trasferimento=transfer,Risultati=full,Conteggi=counts,Esiti=status,
                 Conflitti=full[full$Reconciliation=="CONFLITTO_DA_REVISIONARE",,drop=FALSE],
                 Da_revisionare=full[full$Review_Required,,drop=FALSE],Cambi_Nome_Rango=full[changed,,drop=FALSE],
                 Confronto_versioni=comparison,
                 Candidati=if(length(candidates)) do.call(rbind,candidates) else data.frame(note="Nessun candidato"),
                 ID_ripetuti=if(length(dup)) do.call(rbind,dup) else data.frame(note="Nessuna ripetizione"),
                 Audit_ID_input=alias_audit,Campione_validazione=validation$Campione_validazione,
                 Revisione_esperta=validation$Revisione_esperta,Metriche_validazione=metrics,
                 Confronto_rWCVP=benchmark,Fonti=manifest,Metodo=notes)
  wb <- openxlsx::createWorkbook(); text_style <- openxlsx::createStyle(numFmt="@")
  for(n in names(tables)) {
    tab <- tables[[n]]
    if(nrow(tab)>1048575L) stop("Foglio oltre il limite Excel: ",n)
    openxlsx::addWorksheet(wb,n)
    openxlsx::writeData(wb,n,tab,keepNA=FALSE,withFilter=nrow(tab)>0)
    openxlsx::freezePane(wb,n,firstRow=TRUE)
    openxlsx::setColWidths(wb,n,cols=seq_len(ncol(tab)),widths=24)
    idcols <- which(grepl("(^|_)(id|key)($|_)",tolower(names(tab))))
    if(length(idcols) && nrow(tab)>0) openxlsx::addStyle(wb,n,text_style,
                                                         rows=2:(nrow(tab)+1L),cols=idcols,gridExpand=TRUE,stack=TRUE)
  }
  tmp <- tempfile(pattern="taxon_v6_",tmpdir=dirname(OUTPUT),fileext=".xlsx")
  on.exit(unlink(tmp),add=TRUE)
  openxlsx::saveWorkbook(wb,tmp,overwrite=FALSE)
  exported <- as.data.frame(readxl::read_excel(tmp,sheet="Risultati",col_types="text"))
  check_preserved(dat,exported)
  tr <- as.data.frame(readxl::read_excel(tmp,sheet="Trasferimento",col_types="text"))
  stopifnot(nrow(tr)==nrow(dat),identical(tr$species_name_originale,as.character(dat$species_name)),
            identical(as.integer(tr$record_key),seq_len(nrow(dat))))
  for(c in c("IPNI_ID","IPNI_ID_Accepted","Final_WCVP_ID","Final_WFO_ID"))
    stopifnot(identical(exported[[c]],as.character(full[[c]])))
  assert_sources(manifest)
  if(file.exists(OUTPUT) || !file.rename(tmp,OUTPUT)) stop("Impossibile finalizzare output senza sovrascrittura")
  print(counts,row.names=FALSE); print(status,row.names=FALSE)
  message("Completato e riletto: ",normalizePath(OUTPUT),". Nessuna riga eliminata.")
}

if(Sys.getenv("TAXON_TEST_ONLY")=="1") self_tests() else if(Sys.getenv("TAXON_SOURCE_ONLY")!="1") main()
