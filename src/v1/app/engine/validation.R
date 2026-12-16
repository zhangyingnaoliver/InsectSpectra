# All tabular identities enter as text, including leading zeros.
check <- function(ok, message) {
  if (length(ok)!=1L || is.na(ok) || !ok) stop(message,call.=FALSE)
}
read_contract <- function(path) {
  x <- utils::read.csv(path, colClasses="character", fileEncoding="UTF-8-BOM", check.names=FALSE,
                       stringsAsFactors=FALSE,na.strings=NULL,comment.char="")
  check(!anyDuplicated(names(x)),paste("Duplicate input columns:",basename(path)))
  x
}
require_fields <- function(tab,fields) {
  check(all(fields %in% names(tab)),paste("Missing columns:",paste(setdiff(fields,names(tab)),collapse=",")))
}
ids_ok <- function(ids) !anyNA(ids) && all(nzchar(ids)) && all(trimws(ids)==ids)
unique_ids <- function(ids) ids_ok(ids) && !anyDuplicated(ids)
finite_numeric <- function(v,label) {
  ans <- suppressWarnings(as.numeric(v))
  check(all(is.finite(ans)),paste("Invalid numeric",label));ans
}
read_x <- function(path,axis_table) {
  x <- read_contract(path)
  check(identical(names(x),c("spectrum_id",axis_table$feature_id)),"Spectrum columns or axis do not match")
  check(unique_ids(x$spectrum_id),"Duplicate/blank spectrum ID")
  values <- lapply(x[-1],finite_numeric,label="spectral intensity")
  X <- do.call(cbind,values);rownames(X) <- x$spectrum_id
  X
}
check_meta <- function(meta,with_y=TRUE) {
  require_fields(meta,c("observation_id","group_id"))
  check(nrow(meta)>0 && unique_ids(meta$observation_id) && ids_ok(meta$group_id),"Missing/duplicate ID or unknown evaluation group")
  if (with_y) {
    require_fields(meta,c("time_value","time_unit","time_origin","time_kind","organism","group_basis"))
    for (k in c("time_unit","time_origin","time_kind","organism")) {
      check(ids_ok(meta[[k]]) && length(unique(meta[[k]]))==1L,paste("Mixed or missing",k))
    }
    check(all(meta$group_basis %in% c("verified_source","verified_code")),"Unknown source evidence in grouped evaluation")
  }
}
check_partition <- function(ix,parent,groups,fold_col) {
  require_fields(ix,c("observation_id","role",fold_col))
  check(nrow(ix)>0 && ids_ok(ix[[fold_col]]),"Empty CV scope or fold")
  folds <- split(ix,ix[[fold_col]])
  check(length(folds)>=2L,"At least two group folds required")
  assessed <- character()
  for (f in folds) {
    id <- f$observation_id;is_tr <- f$role=="train"
    check(all(f$role %in% c("train","assessment")) && any(is_tr) && any(!is_tr),"Invalid or empty fold role")
    check(unique_ids(id) && setequal(id,parent),"Fold membership must cover each parent row once")
    check(!length(intersect(groups[id[is_tr]],groups[id[!is_tr]])),"A group crosses training and assessment")
    assessed <- c(assessed,id[!is_tr])
  }
  check(unique_ids(assessed) && setequal(assessed,parent),"Each observation needs exactly one out-of-fold prediction")
  folds
}
validate_indices <- function(part,inner,ids,groups,design) {
  require_fields(part,c("scope","repeat_id","outer_fold","observation_id","role"))
  require_fields(inner,c("scope","inner_fold","observation_id","role"))
  check(ids_ok(part$scope) && setequal(unique(part$scope),unique(inner$scope)),"Unmatched outer and inner scopes")
  final <- part[part$scope=="FINAL",,drop=FALSE]
  check(unique_ids(final$observation_id) && setequal(final$observation_id,ids) && all(final$role=="train"),"FINAL must be the entire development cohort")
  outer <- part[part$scope!="FINAL",,drop=FALSE]
  if (design=="group_nested") {
    check(nrow(outer)>0 && ids_ok(outer$repeat_id) && ids_ok(outer$outer_fold),"Missing nested folds")
    pairs <- unique(outer[c("scope","repeat_id","outer_fold")])
    check(!anyDuplicated(pairs$scope) && !anyDuplicated(pairs[c("repeat_id","outer_fold")]),"Ambiguous repeat/fold identity")
    for(rep in split(outer,outer$repeat_id))check_partition(rep,ids,groups,"outer_fold")
  } else check(!nrow(outer),"Holdout design should only supply FINAL selection scope")
  scopes <- c(unique(outer$scope),"FINAL")
  result <- list()
  for(scope in scopes) {
    ix <- part[part$scope==scope,,drop=FALSE]
    train <- ix$observation_id[ix$role=="train"]
    folds <- check_partition(inner[inner$scope==scope,,drop=FALSE],train,groups,"inner_fold")
    result[[scope]] <- list(train=train, assess=ix$observation_id[ix$role=="assessment"],
      repeat_id=ix$repeat_id[1],outer_fold=ix$outer_fold[1],folds=folds)
  }
  result
}
validate_grid <- function(grid,settings) {
  require_fields(grid,c("config_id","family_id","preproc_id","tie_rank","params_json"))
  order <- unname(unlist(settings$family_order))
  allowed <- c("PLSR","ENET","SVR","RF","XGB","ANN")
  check(length(order)>0 && unique_ids(order) && all(order%in%allowed),"Invalid predeclared family priority")
  check(unique_ids(grid$config_id) && setequal(grid$family_id,c(order,"MEAN")) && sum(grid$family_id=="MEAN")==1,"Grid does not match frozen family scope")
  check(all(grid$preproc_id[grid$family_id!="MEAN"]%in%c("RAW","SNV","D2_11_SNV","D2_21_SNV")),"Unknown transform in grid")
  check(grid$preproc_id[grid$family_id=="MEAN"] %in% c("NONE","RAW"),"Mean baseline must use raw input")
  grid$tie_rank <- finite_numeric(grid$tie_rank,"tie_rank")
  check(all(grid$tie_rank==floor(grid$tie_rank)) && !anyDuplicated(grid[c("family_id","tie_rank")]),"Ambiguous rule for numerical ties")
  grid
}
choose <- function(scores,priority,gap) {
  idx <- setNames(rep(NA_integer_,length(priority)),priority)
  for (f in priority) {
    available <- which(scores$family_id==f & is.finite(scores$rmse))
    if (!length(available)) next
    best <- min(scores$rmse[available])
    tied <- available[scores$rmse[available]-best<=1e-12*max(1,abs(best))]
    idx[f] <- tied[which.min(scores$tie_rank[tied])]
  }
  selector <- NA_character_
  if (!anyNA(idx)) {
    rmses <- scores$rmse[idx]
    selector <- priority[which(rmses<=min(rmses)*(1+gap))[1]]
  }
  list(family_rows=idx,selector=selector)
}
metric_vector <- function(y,p) {
  ok <- is.finite(p) & is.finite(y);n <- length(y)
  out <- c(n=n,n_valid=sum(ok),rmse=NA_real_,mae=NA_real_,bias=NA_real_,r2=NA_real_)
  if (n && all(ok)) {
    err <- p-y;sst <- sum((y-mean(y))^2)
    out[c("rmse","mae","bias","r2")] <- c(sqrt(mean(err^2)),mean(abs(err)),mean(err),if(sst>0)1-sum(err^2)/sst else NA_real_)
  }
  out
}

