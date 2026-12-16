# Recipe and portable R learner bundle. The fitted estimator owns all fold-learned parameters.
u3_spectral_ids <- function(x,n) {
  if(!is.character(x) || length(x)!=n || anyNA(x) || any(!nzchar(x)) ||
     any(trimws(x)!=x) || anyDuplicated(x)) stop("Spectral identifiers must be unique, nonempty text.")
  x
}

u3_read_axis <- function(path) {
  z <- utils::read.csv(path, check.names=FALSE, colClasses="character", fileEncoding="UTF-8-BOM",
                       na.strings=character(), stringsAsFactors=FALSE)
  if (!identical(names(z),c("feature_id","wavenumber_cm_1"))) stop("Expected U2 feature_id,wavenumber_cm_1 axis.")
  keys <- u3_spectral_ids(z$feature_id,nrow(z))
  axis <- as.numeric(z$wavenumber_cm_1)
  if (length(axis)<2L || any(!is.finite(axis)) || any(diff(axis)<=0)) stop("Invalid or unordered physical coordinates.")
  list(axis=axis,feature_names=keys)
}

u3_read_spectra <- function(path,feature_names) {
  z <- utils::read.csv(path,check.names=FALSE,colClasses=c("character",rep("numeric",length(feature_names))),
                       fileEncoding="UTF-8-BOM",na.strings=character(),stringsAsFactors=FALSE)
  if (nrow(z)<1L || !identical(names(z),c("spectrum_id",feature_names)))
    stop("Only spectrum_id and the saved ordered spectral columns are accepted.")
  ids <- u3_spectral_ids(z[[1L]],nrow(z))
  X <- as.matrix(z[,-1L,drop=FALSE]);rownames(X)<-ids
  if(any(!is.finite(X))) stop("Nonfinite spectral intensity.")
  X
}

u3_recipe <- function(axis,feature_names,preproc_id,window=NULL,axis_atol=1e-6,spacing_atol=1e-6) {
  if (!is.numeric(axis) || length(axis)<2L || any(!is.finite(axis)) || any(diff(axis)<=0))
    stop("Expected increasing finite axis in cm^-1.")
  keys <- u3_spectral_ids(feature_names,length(axis))
  allowed <- c("NONE","RAW","SNV","D2_11_SNV","D2_21_SNV")
  if (length(preproc_id)!=1L || !preproc_id %in% allowed) stop("Unsupported spectral representation.")
  if (length(axis_atol)!=1L || !is.finite(axis_atol) || axis_atol<0 ||
      length(spacing_atol)!=1L || !is.finite(spacing_atol) || spacing_atol<0)
    stop("Invalid declared absolute tolerance.")
  if (!is.null(window) && (!is.numeric(window) || length(window)!=2L || any(!is.finite(window)) ||
                           window[1]>=window[2])) stop("Expected ordered, open physical interval.")
  keep <- if(is.null(window) || preproc_id=="NONE") seq_along(axis) else which(axis>window[1] & axis<window[2])
  snv <- preproc_id %in% c("SNV","D2_11_SNV","D2_21_SNV")
  if(length(keep)<if(snv) 2L else 1L) stop("Insufficient grid coverage for this recipe.")
  width <- switch(preproc_id,D2_11_SNV=11L,D2_21_SNV=21L,0L)
  dx <- mean(diff(axis))
  if(width && (length(axis)<width || max(abs(diff(axis)-dx))>spacing_atol))
    stop("SG requires a full uniform spectral grid and enough points for the declared width.")
  structure(list(version="U3.1",preproc_id=preproc_id,axis=as.numeric(axis),feature_names=keys,
                 keep=keep,window=window,sg_width=width,sg_degree=3L,sg_derivative=2L,
                 dx=dx,snv=snv,min_snv_sd=1e-12,axis_atol=axis_atol,spacing_atol=spacing_atol,
                 axis_unit="cm^-1",signal_unit="absorbance"), class="u3_recipe")
}

u3_transform <- function(X,axis,recipe,axis_unit="cm^-1",signal_unit="absorbance") {
  if(!inherits(recipe,"u3_recipe") || !identical(recipe$version,"U3.1"))
    stop("Unsupported spectral recipe.")
  if(!identical(axis_unit,recipe$axis_unit) || !identical(signal_unit,recipe$signal_unit))
    stop("Spectrum units differ from the recipe.")
  if(!is.matrix(X) || !is.numeric(X) || nrow(X)<1L || !identical(colnames(X),recipe$feature_names) ||
     any(!is.finite(X))) stop("Nonfinite values or mismatched spectral feature names/order.")
  u3_spectral_ids(rownames(X),nrow(X))
  if(!is.numeric(axis) || length(axis)!=length(recipe$axis) || any(!is.finite(axis)) ||
     any(diff(axis)<=0) || max(abs(axis-recipe$axis))>recipe$axis_atol)
    stop("Physical grid differs from the fitted recipe.")
  full <- X
  if(recipe$sg_width>0L) {
    for(i in seq_len(nrow(X))) full[i,] <- as.numeric(signal::sgolayfilt(
      X[i,],p=recipe$sg_degree,n=recipe$sg_width,m=recipe$sg_derivative,ts=recipe$dx))
  }
  z <- full[,recipe$keep,drop=FALSE]
  if(recipe$snv) {
    sd_row <- apply(z,1L,stats::sd)
    if(any(!is.finite(sd_row)) || any(sd_row<=recipe$min_snv_sd))
      stop("SNV failed for constant or near-constant spectra.")
    z <- sweep(sweep(z,1L,rowMeans(z),"-"),1L,sd_row,"/")
  }
  if(any(!is.finite(z))) stop("Nonfinite transformed spectrum.")
  z
}

u3_save_bundle <- function(obj,recipe,path,context=list()) {
  if(!inherits(obj,"u3_model") || !inherits(recipe,"u3_recipe") ||
     !identical(obj$preproc_id,recipe$preproc_id) ||
     !identical(obj$feature_names,recipe$feature_names[recipe$keep]) || !is.list(context))
    stop("Learner and spectral recipe disagree.")
  if(file.exists(path)) stop("A bundle already exists at the destination.")
  packages <- unique(c(switch(obj$family_id, PLSR="pls",SVR="e1071",ENET="glmnet",RF="randomForest",
                             XGB="xgboost",ANN="nnet",MEAN=character()), if(recipe$sg_width>0L) "signal"))
  versions <- if(length(packages)) setNames(vapply(packages,function(pkg)
    as.character(utils::packageVersion(pkg)), character(1)),packages) else character()
  if(obj$family_id=="XGB") {
    obj$model <- xgboost::xgb.save.raw(obj$model,raw_format="ubj")
    obj$model_format <- "xgboost_ubj"
  }
  result <- list(format="insect-spectra-U3.1",recipe=recipe,model=obj,context=context,
                 R_version=R.version.string,packages=versions)
  temporary <- tempfile(pattern=".model-",tmpdir=dirname(path))
  on.exit(unlink(temporary),add=TRUE)
  saveRDS(result,temporary,version=3)
  if(file.exists(path) || !file.rename(temporary,path)) stop("Failed to publish the fitted model bundle.")
  invisible(path)
}

u3_load_bundle <- function(path) {
  b <- readRDS(path)
  if(!is.list(b) || !identical(b$format,"insect-spectra-U3.1") ||
     !inherits(b$recipe,"u3_recipe") || !inherits(b$model,"u3_model")) stop("Unrecognized model bundle.")
  if(!identical(b$recipe$feature_names[b$recipe$keep],b$model$feature_names) ||
      !identical(b$model$preproc_id,b$recipe$preproc_id)) stop("Inconsistent model and spectral recipe.")
  if(b$model$family_id=="XGB") {
    if(!identical(b$model$model_format,"xgboost_ubj") || !is.raw(b$model$model)) stop("Missing native XGBoost bytes.")
    b$model$model <- xgboost::xgb.load.raw(b$model$model)
    b$model$model_format <- NULL
  }
  b
}

u3_predict_bundle <- function(bundle,X,axis,axis_unit="cm^-1",signal_unit="absorbance") {
  z <- u3_transform(X,axis,bundle$recipe,axis_unit,signal_unit)
  predict_model(bundle$model,z)
}

