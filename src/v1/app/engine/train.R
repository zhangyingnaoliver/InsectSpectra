# Rscript --vanilla train.R FROZEN_DIR EMPTY_OUTPUT_DIR
options(stringsAsFactors=FALSE, digits=17)
args <- commandArgs(trailingOnly=TRUE)
if(length(args)!=2L)stop("Usage: train.R frozen_dir empty_output_dir")
script <- sub("^--file=","",grep("^--file=",commandArgs(),value=TRUE)[1])
engine <- dirname(normalizePath(script))
for(file in c("validation.R","evaluate.R","spectra.R","learners.R"))source(file.path(engine,file),encoding="UTF-8")
for(pkg in c("jsonlite","digest"))check(requireNamespace(pkg,quietly=TRUE),paste("Missing dependency",pkg))
frozen <- normalizePath(args[1],mustWork=TRUE)
out <- args[2]
if(!dir.exists(out))check(dir.create(out,recursive=TRUE),"Cannot create output directory")
check(!length(list.files(out,all.files=TRUE,no..=TRUE)),"Preserve existing output; use a new directory")
write_export <- function(x,path) utils::write.csv(x,path,row.names=FALSE,na="",fileEncoding="UTF-8")
json <- function(x,path) jsonlite::write_json(x,path,auto_unbox=TRUE,pretty=TRUE,digits=NA,na="null",null="null")
file_sha <- function(path) digest::digest(readBin(path,"raw",n=file.info(path)$size),algo="sha256",serialize=FALSE)
append_export <- function(x,name) {
  path <- file.path(out,name)
  exists <- file.exists(path)
  utils::write.table(x,path,sep=",",row.names=FALSE,col.names=!exists,append=exists,qmethod="double",na="",fileEncoding="UTF-8")
}
settings <- jsonlite::fromJSON(paste(readLines(file.path(frozen,"settings.json"),encoding="UTF-8",warn=FALSE),collapse="\n"),simplifyVector=TRUE)
design <- settings$design
check(design %in% c("group_nested","group_holdout"),"Unrecognized design")
priority <- unname(unlist(settings$family_order))
gap <- settings$near_optimal_fraction
check(length(gap)==1L && is.finite(gap) && gap>=0 && gap<=1,"Invalid near-optimal fraction")
check(length(settings$seed)==1L && is.finite(settings$seed),"Missing frozen seed")
axis_table <- read_contract(file.path(frozen,"axis.csv"))
require_fields(axis_table,c("feature_id","wavenumber_cm_1"))
axis <- finite_numeric(axis_table$wavenumber_cm_1,"axis")
check(length(axis)>=2L && all(diff(axis)>0) && unique_ids(axis_table$feature_id),"Invalid ordered axis")
meta <- read_contract(file.path(frozen,"observations.csv"));check_meta(meta)
ids <- meta$observation_id
groups <- setNames(meta$group_id,ids)
y <- setNames(finite_numeric(meta$time_value,"development time"),ids)
X <- read_x(file.path(frozen,"spectra.csv"),axis_table)
check(setequal(rownames(X),ids),"Development metadata and spectra differ")
grid <- validate_grid(read_contract(file.path(frozen,"candidates.csv")),settings)
scopes <- validate_indices(read_contract(file.path(frozen,"partitions.csv")),
    read_contract(file.path(frozen,"inner.csv")),ids,groups,design)
if(design=="group_holdout") {
  hgroups <- read_contract(file.path(frozen,"sealed","holdout_groups.csv"))
  check(setequal(names(hgroups),c("observation_id","group_id")),"Pre-lock holdout group file must contain only ID/group")
  check_meta(hgroups,FALSE)
  check(!length(intersect(ids,hgroups$observation_id)) && !length(intersect(groups,hgroups$group_id)),"Holdout leakage: groups or IDs overlap development")
}
active <- grid[grid$family_id!="MEAN",,drop=FALSE]
baseline <- grid[grid$family_id=="MEAN",,drop=FALSE]
seed_for <- function(key,row) {
  n <- switch(row$family_id,RF=1L,XGB=1L,ANN=3L,0L)
  vapply(seq_len(n),function(i) {
    hex <- digest::digest(charToRaw(enc2utf8(paste(settings$seed,key,row$config_id,i,sep="|"))),algo="sha256",serialize=FALSE)
    as.integer((as.double(strtoi(substr(hex,1,4),16L))*65536+strtoi(substr(hex,5,8),16L)) %% 2147483646 + 1)
  },integer(1))
}
attempt <- function(call) tryCatch(list(ok=TRUE,value=call),error=function(e)
  list(ok=FALSE,reason=conditionMessage(e),init_log=e$init_log))
fallback <- function(value,default) if(is.null(value))default else value
recipe_for <- function(row) {
  u3_recipe(axis,axis_table$feature_id,if(row$family_id=="MEAN")"RAW" else row$preproc_id,
    window=settings$window,axis_atol=fallback(settings$axis_atol,1e-6),spacing_atol=fallback(settings$spacing_atol,1e-6))
}
# Per-split caches contain deterministic row-wise operations only; each fitted learner is new.
cached_x <- function(cache,tag,raw,row,rec) {
  key <- paste(tag,row$preproc_id,sep=":")
  if(!exists(key,cache,inherits=FALSE))assign(key,attempt(u3_transform(raw,axis,rec)),cache)
  obj <- get(key,cache,inherits=FALSE)
  if(!obj$ok)stop(obj$reason,call.=FALSE)
  obj$value
}
fit_task <- function(scope,fold,phase,row,train_raw,train_y,cache) {
  key <- paste(scope,fold,phase,sep="/")
  seeds <- seed_for(key,row)
  ans <- attempt({
    check(identical(rownames(train_raw),names(train_y)),"Training ID order mismatch")
    rec <- recipe_for(row)
    xtr <- cached_x(cache,"train",train_raw,row,rec)
    model <- fit_model(xtr,unname(train_y),row,seeds)
    list(recipe=rec,model=model)
  })
  reason <- if(ans$ok)"" else ans$reason
  init <- if(ans$ok)ans$value$model$init_log else ans$init_log
  append_export(data.frame(scope=scope,fold=fold,phase=phase,config_id=row$config_id,family_id=row$family_id,
     n_train=length(train_y),seeds=paste(seeds,collapse=";"),status=if(ans$ok)"ok" else "failed",reason=reason,
     ann_init_log=if(is.null(init))"" else as.character(jsonlite::toJSON(init,digits=NA,na="null",auto_unbox=TRUE))),
     "fit_log.csv")
  ans
}
predict_task <- function(fit,row,raw,cache) {
  if(!fit$ok)return(list(ok=FALSE,reason=fit$reason))
  attempt({
    xx <- cached_x(cache,"assessment",raw,row,fit$value$recipe)
    pr <- as.numeric(predict_model(fit$value$model,xx))
    check(length(pr)==nrow(raw) && all(is.finite(pr)),"Incomplete or nonfinite predictions")
    pr
  })
}
select_parent <- function(scope,split) {
  parent <- split$train
  oof <- matrix(NA_real_,length(parent),nrow(active),dimnames=list(parent,active$config_id))
  for(fold in names(split$folds)) {
    ix <- split$folds[[fold]]
    tr <- ix$observation_id[ix$role=="train"];te <- ix$observation_id[ix$role=="assessment"]
    trX <- X[tr,,drop=FALSE];teX <- X[te,,drop=FALSE]
    cache <- new.env(parent=emptyenv())
    for(j in seq_len(nrow(active))) {
      row <- active[j,,drop=FALSE]
      fit <- fit_task(scope,fold,"inner",row,trX,y[tr],cache)
      pred <- predict_task(fit,row,teX,cache)
      if(pred$ok)oof[te,j] <- pred$value
      append_export(data.frame(scope=scope,inner_fold=fold,config_id=row$config_id,observation_id=te,
        observed=unname(y[te]),predicted=oof[te,j],reason=if(pred$ok)"" else pred$reason),"inner_predictions.csv")
    }
  }
  sc <- active
  sc$n_expected <- length(parent)
  sc$n_valid <- colSums(is.finite(oof))
  sc$rmse <- vapply(seq_len(nrow(sc)),function(j)unname(metric_vector(y[parent],oof[,j])["rmse"]),numeric(1))
  append_export(cbind(scope=scope,sc),"candidate_scores.csv")
  selection <- choose(sc,priority,gap)
  rows <- lapply(priority,function(f) {
    i <- unname(selection$family_rows[f]);if(is.na(i))NULL else sc[i,names(grid),drop=FALSE]
  })
  names(rows) <- priority; rows$MEAN <- baseline
  selected <- selection$selector
  sels <- do.call(rbind,lapply(c(priority,"MEAN","SELECTOR"),function(object) {
    fam <- if(object=="SELECTOR")selected else object
    row <- if(is.na(fam))NULL else rows[[fam]]
    data.frame(scope=scope,object=object,family_id=fam,config_id=if(is.null(row))NA_character_ else row$config_id,
      inner_rmse=if(is.null(row)||fam=="MEAN")NA_real_ else sc$rmse[match(row$config_id,sc$config_id)],
      status=if(is.null(row))"no_complete_selection" else "locked")
  }))
  append_export(sels,"selections.csv")
  list(rows=rows,selector=selected)
}
predict_set <- function(scope,repeat_id,fold,raw,selection,fits) {
  cache <- new.env(parent=emptyenv())
  results <- list()
  for(fam in c(priority,"MEAN")) {
    row <- selection$rows[[fam]]
    result <- if(is.null(row))list(ok=FALSE,reason="no_complete_candidate") else predict_task(fits[[fam]],row,raw,cache)
    results[[fam]] <- data.frame(scope=scope,repeat_id=repeat_id,outer_fold=fold,scheme=design,object=fam,
      family_id=fam,config_id=if(is.null(row))NA_character_ else row$config_id,observation_id=rownames(raw),
      predicted=if(result$ok)result$value else NA_real_,status=if(result$ok)"ok" else "failed",
      reason=if(result$ok)"" else result$reason)
  }
  winner <- selection$selector
  sel <- if(!is.na(winner))results[[winner]] else {
    out <- results$MEAN; out$family_id <- NA_character_;out$config_id <- NA_character_;out$predicted <- NA_real_
    out$status <- "failed";out$reason <- "incomplete_family_comparison";out
  }
  sel$object <- "SELECTOR"
  do.call(rbind,c(results,list(SELECTOR=sel)))
}
all_pred <- list()
for(scope in names(scopes)) {
  split <- scopes[[scope]]
  selection <- select_parent(scope,split)
  cache <- new.env(parent=emptyenv())
  fits <- list();training_x <- X[split$train,,drop=FALSE]
  for(fam in c(priority,"MEAN")) {
    row <- selection$rows[[fam]]
    if(!is.null(row))fits[[fam]] <- fit_task(scope,"REFIT","refit",row,training_x,y[split$train],cache)
  }
  if(scope!="FINAL") {
    pred <- predict_set(scope,split$repeat_id,split$outer_fold,X[split$assess,,drop=FALSE],selection,fits)
    pred$observed <- unname(y[pred$observation_id]);pred$group_id <- unname(groups[pred$observation_id])
    all_pred[[scope]] <- pred
  } else {
    winner <- selection$selector
    available <- !is.na(winner) && isTRUE(fits[[winner]]$ok)
    selected_id <- if(is.na(winner))NA_character_ else selection$rows[[winner]]$config_id
    context <- list(project_id=settings$project_id,organism=unique(meta$organism),time_kind=unique(meta$time_kind),
      time_origin=unique(meta$time_origin),time_unit=unique(meta$time_unit),training_range=range(y),
      group_basis=unique(meta$group_basis),n_training=length(y),n_groups=length(unique(groups)),
      selected_config=selected_id,selected_family=winner,seed=settings$seed,near_optimal_fraction=gap,
      settings_sha256=file_sha(file.path(frozen,"settings.json")),grid_sha256=file_sha(file.path(frozen,"candidates.csv")))
    if(available) {
      fit <- fits[[winner]];row <- selection$rows[[winner]]
      replay <- predict_task(fit,row,head(training_x,3),new.env(parent=emptyenv()))
      check(replay$ok,"Selected model failed in-memory replay")
      write_export(data.frame(observation_id=head(rownames(training_x),3),predicted=replay$value),file.path(out,"before_save_replay.csv"))
      u3_save_bundle(fit$value$model,fit$value$recipe,file.path(out,"model.rds"),context)
    }
    lock <- list(model_available=available,selected_family=winner,selected_config=selected_id,
       model_sha256=if(available)file_sha(file.path(out,"model.rds")) else NA_character_,
       decisions=utils::read.csv(file.path(out,"selections.csv"),encoding="UTF-8",stringsAsFactors=FALSE),
       refit_status=lapply(c(priority,"MEAN"),function(fam)list(family_id=fam,ok=isTRUE(fits[[fam]]$ok))))
    lock$decisions <- lock$decisions[lock$decisions$scope=="FINAL",,drop=FALSE]
    json(lock,file.path(out,"final_lock.json"))
    if(design=="group_holdout") {
      # No evaluation labels were loaded for model choice, fit, or prediction.
      HX <- read_x(file.path(frozen,"sealed","holdout_spectra.csv"),axis_table)
      check(setequal(rownames(HX),hgroups$observation_id),"Sealed spectra and frozen group manifest differ")
      blind <- predict_set("HOLDOUT","1","holdout",HX,selection,fits)
      write_export(blind,file.path(out,"holdout_predictions_before_labels.csv"))
      hold <- read_contract(file.path(frozen,"sealed","holdout_y.csv"));check_meta(hold)
      ix <- match(hgroups$observation_id,hold$observation_id)
      check(nrow(hold)==nrow(hgroups) && !anyNA(ix) && identical(hgroups$group_id,hold$group_id[ix]),"Holdout labels or groups do not match pre-lock manifest")
      for(k in c("time_unit","time_origin","time_kind","organism"))check(identical(unique(hold[[k]]),unique(meta[[k]])),paste("Holdout differs in",k))
      hy <- setNames(finite_numeric(hold$time_value,"holdout time"),hold$observation_id)
      hg <- setNames(hold$group_id,hold$observation_id)
      blind$observed <- unname(hy[blind$observation_id]);blind$group_id <- unname(hg[blind$observation_id]);all_pred$HOLDOUT <- blind
    }
  }
}
pred <- do.call(rbind,all_pred)
write_export(pred,file.path(out,"predictions.csv"));write_evaluation(pred,out)
writeLines(capture.output(sessionInfo()),file.path(out,"session_info.txt"))
json(list(status=if(available)"fit_complete" else "selection_or_refit_unavailable",
    design=design,model_available=available,selected_family=winner,selected_config=selected_id,
    n_training=length(ids),n_groups=length(unique(groups)),n_grid=nrow(grid),
    outer_prediction_rows=nrow(pred),valid_prediction_rows=sum(is.finite(pred$predicted)),
    evaluation_unit=unique(meta$time_unit),source_evidence=unique(meta$group_basis)),
    file.path(out,"training_summary.json"))

