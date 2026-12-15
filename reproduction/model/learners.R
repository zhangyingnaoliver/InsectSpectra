# Generalized from stage 8.3 learners.R. All estimators in this file receive only the
# current training partition. Model-specific scalings are carried by the fitted object.
# Fixed candidate/budget membership is checked by the driver, mathematical validity here.
u3_error <- function(kind, code, message, details=list(), warnings=character(), init_log=NULL) {
  stop(structure(list(message=message, call=NULL, code=code, details=details,
                      warnings=warnings, init_log=init_log), class=c(kind, "error", "condition")))
}

u3_guard <- function(expr, stage, context) {
  logs <- character()
  result <- tryCatch(withCallingHandlers(expr, warning=function(w) {
    logs <<- c(logs, conditionMessage(w))
    invokeRestart("muffleWarning")
  }), error=function(e) e)
  if (inherits(result, stage)) {
    result$details <- utils::modifyList(context, result$details)
    result$warnings <- c(result$warnings, logs)
    stop(result)
  }
  if (inherits(result, "error"))
    u3_error(stage, "backend_error", conditionMessage(result), context, logs)
  # randomForest warns about small counts of distinct numeric response values.
  # The task explicitly declares time regression. Preserve this advisory in the log.
  advisory <- if (identical(context$family_id,"RF"))
    grepl("response has five or fewer unique values", logs, fixed=TRUE) else rep(FALSE,length(logs))
  if (any(advisory)) result$warnings <- unique(c(result$warnings,logs[advisory]))
  if (any(!advisory))
    u3_error(stage, "warning_requires_review", paste(logs, collapse=" | "), context, logs,
              if(is.list(result)) result$init_log else NULL)
  result
}

u3_rng <- function(seed, expr) {
  has_seed <- exists(".Random.seed", envir=.GlobalEnv, inherits=FALSE)
  old_state <- if (has_seed) get(".Random.seed", envir=.GlobalEnv)
  old_kind <- RNGkind()
  on.exit({
    do.call(RNGkind, as.list(old_kind))
    if (has_seed) assign(".Random.seed", old_state, envir=.GlobalEnv)
    else if (exists(".Random.seed", envir=.GlobalEnv, inherits=FALSE)) rm(".Random.seed", envir=.GlobalEnv)
  })
  RNGkind("Mersenne-Twister", "Inversion", "Rejection")
  set.seed(as.integer(seed))
  force(expr)
}

u3_contract_x <- function(X, n_min, kind) {
  if (!is.matrix(X) || !is.numeric(X) || nrow(X)<n_min || ncol(X)<1L || any(!is.finite(X)))
    u3_error(kind, "invalid_features", "Expected a finite numeric matrix with at least one ordered column.")
  if (is.null(colnames(X)) || anyNA(colnames(X)) || any(!nzchar(colnames(X))) || anyDuplicated(colnames(X)))
    u3_error(kind, "invalid_features", "Duplicate or missing feature names.")
}
u3_parameters <- function(fam, p, width) {
  schema <- switch(fam, PLSR="ncomp", SVR=c("cost","gamma_factor","epsilon"),
    ENET=c("lambda","alpha"), RF=c("nodesize","mtry"), XGB=c("max_depth","eta","nrounds"),
    ANN=c("n_pc","hidden_units","decay"), MEAN=character(0))
  keys <- names(p)
  if (fam=="SVR" && "gamma" %in% keys) schema <- c(schema,"gamma")
  scalar <- function(x) is.numeric(x) && length(x)==1L && is.finite(x)
  integer_fields <- intersect(keys,c("ncomp","nodesize","mtry","max_depth","nrounds","n_pc","hidden_units"))
  if (!is.list(p) || anyDuplicated(keys) || !setequal(keys,schema) ||
      !all(vapply(p,scalar,logical(1))) ||
      any(vapply(p[integer_fields],function(x) x<1 || x>.Machine$integer.max || x!=floor(x),logical(1))))
    u3_error("u3_fit_error","invalid_parameters","Invalid parameter names, types or integer bounds.")
  valid <- switch(fam, PLSR=p$ncomp<=width, MEAN=TRUE,
    SVR=p$cost>0 && p$gamma_factor>0 && p$epsilon>=0 &&
      (is.null(p[["gamma"]]) || isTRUE(all.equal(p[["gamma"]],p$gamma_factor/width,tolerance=1e-12))),
    ENET=p$lambda>0 && p$alpha>=0 && p$alpha<=1 && width>=2L,
    RF=p$mtry<=width, XGB=p$eta>0 && p$eta<=1, ANN=p$n_pc<=width && p$decay>=0)
  if (!isTRUE(valid)) u3_error("u3_fit_error","invalid_parameters","Parameter outside its numerical or data-dependent bounds.")
}

u3_rank <- function(values) sum(values>1e-10*max(values))
u3_check_rank <- function(rank,n,requested) {
  if(requested>min(rank,n-1L))
    u3_error("u3_fit_error","insufficient_rank","Requested component count exceeds current training rank.",
              list(effective_rank=rank,requested=requested))
}
u3_std <- function(X,center,scale) sweep(sweep(X,2L,center,"-"),2L,scale,"/")
u3_ann_scores <- function(t,X) {
  projected <- sweep(X,2L,t$x_center,"-") %*% t$rotation
  u3_std(projected,t$score_center,t$score_scale)
}
ann_member_status <- function(fit,expected_weights) {
  if(inherits(fit,"error")) return(list(valid=FALSE,reason=conditionMessage(fit)))
  if(length(fit$convergence)!=1L || is.na(fit$convergence) || fit$convergence!=0L)
    return(list(valid=FALSE,reason="nonconvergence"))
  if(length(fit$wts)!=expected_weights || expected_weights>1000 ||
     any(!is.finite(fit$wts)) || length(fit$value)!=1L || !is.finite(fit$value) || any(!is.finite(fit$fitted.values)))
    return(list(valid=FALSE,reason="invalid_weights_objective_or_output"))
  list(valid=TRUE,reason="")
}

u3_ann <- function(X,y,p,seeds) {
  k <- as.integer(p$n_pc)
  h <- as.integer(p$hidden_units)
  pc <- stats::prcomp(X,center=TRUE,scale.=FALSE,retx=FALSE,rank.=k)
  u3_check_rank(u3_rank(pc$sdev),nrow(X),k)
  rot <- pc$rotation[,seq_len(k),drop=FALSE]
  anchors <- apply(abs(rot),2L,which.max)
  rot <- sweep(rot,2L,sign(rot[cbind(anchors,seq_len(k))]),"*")
  score <- sweep(X,2L,pc$center,"-") %*% rot
  t <- list(x_center=pc$center, rotation=rot,score_center=colMeans(score),
            score_scale=apply(score,2L,stats::sd),y_center=mean(y),y_scale=stats::sd(y))
  if(any(!is.finite(c(t$score_scale,t$y_scale))) || any(c(t$score_scale,t$y_scale)<=1e-12))
    u3_error("u3_fit_error","invalid_scale","ANN training PC score or target scale is invalid.")
  sx <- u3_std(score,t$score_center,t$score_scale)
  sy <- (y-t$y_center)/t$y_scale
  logs <- vector("list",3L)
  nets <- vector("list",3L)
  for(i in seq_len(3L)) {
    warns <- character()
    nn <- tryCatch(withCallingHandlers(u3_rng(seeds[i],
      nnet::nnet(x=sx,y=sy,size=h,linout=TRUE,skip=FALSE,entropy=FALSE,softmax=FALSE,
                 decay=p$decay,rang=.5,maxit=1000L,MaxNWts=1000L,abstol=1e-4,reltol=1e-8,Hess=FALSE,trace=FALSE)),
      warning=function(w){warns <<- c(warns,conditionMessage(w));invokeRestart("muffleWarning")}), error=function(e)e)
    status <- ann_member_status(nn,(k+1L)*h+(h+1L))
    if(length(warns)) {status$valid<-FALSE;status$reason<-paste(c(status$reason,"warning_requires_review")[nzchar(c(status$reason,"warning_requires_review"))],collapse=" | ")}
    logs[[i]] <- data.frame(init=i,seed=as.integer(seeds[i]),convergence=if(is.null(nn$convergence))NA_integer_ else nn$convergence,
       objective=if(is.null(nn$value)) NA_real_ else nn$value,valid=status$valid,reason=status$reason,warnings=paste(warns,collapse=" | "))
    if(status$valid) nets[[i]]<-nn
  }
  log <- do.call(rbind,logs)
  if(!all(log$valid)) u3_error("u3_fit_error","ann_member_failure","One or more of three fixed ANN starts was invalid.",
                               warnings=log$warnings[nzchar(log$warnings)],init_log=log)
  list(transform=t,model=nets,init_log=log)
}

fit_model <- function(X,y,row,seeds=integer()) {
  if (!is.data.frame(row) || nrow(row)!=1L || !all(c("family_id","config_id","preproc_id","params_json") %in% names(row)))
    u3_error("u3_fit_error","invalid_parameters","Provide one frozen configuration row.")
  fam <- as.character(row$family_id); cid <- as.character(row$config_id)
  context <- list(family_id=fam,config_id=cid,preproc_id=as.character(row$preproc_id))
  u3_guard({
    if(!(fam %in% c("PLSR","SVR","ENET","RF","XGB","ANN","MEAN")))
      u3_error("u3_fit_error","invalid_parameters","Unrecognized model family.")
    u3_contract_x(X,2L,"u3_fit_error")
    if(!is.numeric(y) || !is.null(dim(y)) || length(y)!=nrow(X) || any(!is.finite(y)))
      u3_error("u3_fit_error","invalid_target","All training rows must have one finite numeric target.")
    if(is.null(rownames(X)) || anyNA(rownames(X)) || any(!nzchar(rownames(X))) || anyDuplicated(rownames(X)))
      u3_error("u3_fit_error","invalid_training_ids","Training row IDs must be unique.")
    if(!is.null(names(y)) && !is.null(rownames(X)) && !identical(names(y),rownames(X)))
      u3_error("u3_fit_error","invalid_training_ids","Named targets do not match training row IDs.")
    nseed <- switch(fam,RF=1L,XGB=1L,ANN=3L,0L)
    if(length(seeds)!=nseed || (nseed && (!is.numeric(seeds) || any(!is.finite(seeds)) ||
       any(seeds!=floor(seeds) | seeds<=0 | seeds>.Machine$integer.max) || anyDuplicated(seeds))))
      u3_error("u3_fit_error","invalid_seeds","Missing, duplicated or unexpected initialization seeds.")
    p <- jsonlite::fromJSON(as.character(row$params_json),simplifyVector=FALSE);u3_parameters(fam,p,ncol(X))
    obj <- structure(c(context,list(params=p,training_ids=rownames(X),n_train=nrow(X),
      feature_names=colnames(X),seeds=seeds,transform=list(),model=NULL,warnings=character(),init_log=data.frame())),
      class="u3_model")
    if(fam=="MEAN") obj$model<-mean(y)
    if(fam=="PLSR") {
      center <- colMeans(X)
      u3_check_rank(u3_rank(svd(sweep(X,2L,center,"-"),nu=0,nv=0)$d),nrow(X),p$ncomp)
      formula <- stats::as.formula("y ~ x",env=baseenv())
      obj$model <- pls::plsr(formula,data=list(y=y,x=X),ncomp=p$ncomp,method="kernelpls",center=TRUE,scale=FALSE,validation="none",model=FALSE)
      obj$transform <- list(x_center=obj$model$Xmeans,y_center=obj$model$Ymeans)
      if(any(!is.finite(obj$model$coefficients))) stop("Nonfinite PLS coefficients.")
    }
    if(fam=="SVR") {
      obj$params$gamma <- p$gamma_factor/ncol(X)
      obj$transform <- list(x_center=colMeans(X))
      obj$model <- e1071::svm(x=sweep(X,2L,obj$transform$x_center,"-"),y=y,type="eps-regression",kernel="radial",
                  cost=p$cost,gamma=p$gamma_factor/ncol(X),epsilon=p$epsilon,scale=FALSE,cross=0L,
                  tolerance=.001,shrinking=TRUE,cachesize=40L,probability=FALSE)
      if(any(!is.finite(c(obj$model$SV,obj$model$coefs,obj$model$rho)))) stop("Invalid support vectors or coefficients.")
    }
    if(fam=="ENET") {
      xc<-colMeans(X);xcx<-sweep(X,2L,xc,"-");xs<-sqrt(colMeans(xcx^2));xs[xs==0]<-1
      yc<-mean(y);ys<-sqrt(mean((y-yc)^2))
      if(!is.finite(ys) || ys<=1e-12) u3_error("u3_fit_error","invalid_scale","Invalid training target scale.")
      obj$transform<-list(x_center=xc,x_scale=xs,y_center=yc,y_scale=ys)
      path<-sort(unique(c(100,10,1,.1,.01,.001,p$lambda)),decreasing=TRUE);path<-path[path>=p$lambda]
      fit<-glmnet::glmnet(x=sweep(xcx,2L,xs,"/"),y=(y-yc)/ys,alpha=p$alpha,lambda=path,family="gaussian",
              standardize=FALSE,intercept=TRUE,type.gaussian="naive",control=list(thresh=1e-7,maxit=100000L),penalty.factor=rep(1,ncol(X)))
      pos<-which(abs(fit$lambda-p$lambda)<=1e-12*abs(p$lambda))
      if(fit$jerr!=0 || length(pos)!=1L) u3_error("u3_fit_error","incomplete_lambda","Target lambda unavailable or optimizer failure.")
      obj$model<-list(beta=as.numeric(fit$beta[,pos]),intercept=as.numeric(fit$a0[pos]),lambda=fit$lambda[pos],jerr=fit$jerr)
      if(any(!is.finite(c(obj$model$beta,obj$model$intercept)))) stop("Nonfinite glmnet coefficients.")
    }
    if(fam=="RF") {
      obj$model<-u3_rng(seeds[1],randomForest::randomForest(x=X,y=y,ntree=500L,
                     mtry=as.integer(p$mtry),nodesize=as.integer(p$nodesize),replace=TRUE,sampsize=nrow(X),
                     keep.forest=TRUE,importance=FALSE,localImp=FALSE,proximity=FALSE,corr.bias=FALSE))
      if(obj$model$type!="regression" || obj$model$ntree!=500L || is.null(obj$model$forest)) stop("RF regression fit incomplete.")
    }
    if(fam=="XGB") {
      dm<-xgboost::xgb.DMatrix(data=X,label=y,nthread=1L)
      params<-list(objective="reg:squarederror",booster="gbtree",tree_method="hist",device="cpu",nthread=1L,
       max_bin=256L,min_child_weight=1,subsample=1,colsample_bytree=1,colsample_bylevel=1,colsample_bynode=1,
       reg_lambda=1,reg_alpha=0,gamma=0,base_score=mean(y),num_parallel_tree=1L,grow_policy="depthwise",
       max_depth=p$max_depth,eta=p$eta,seed=as.integer(seeds[1]))
      obj$model<-u3_rng(seeds[1],xgboost::xgb.train(params=params,data=dm,nrounds=as.integer(p$nrounds),
             evals=list(),early_stopping_rounds=NULL,verbose=0L))
      if(xgboost::xgb.get.num.boosted.rounds(obj$model)!=p$nrounds) stop("Incomplete boosting rounds.")
    }
    if(fam=="ANN") {
      ann<-u3_ann(X,y,p,seeds)
      obj$transform<-ann$transform;obj$model<-ann$model;obj$init_log<-ann$init_log
    }
    obj
  }, "u3_fit_error",context)
}

predict_model <- function(obj,X) {
  if(!inherits(obj,"u3_model")) u3_error("u3_predict_error","invalid_model","Expected a U3 learner.")
  fam<-obj$family_id
  u3_guard({
    u3_contract_x(X,1L,"u3_predict_error")
    if(!identical(colnames(X),obj$feature_names))
      u3_error("u3_predict_error","feature_order_mismatch","Input feature order differs from fitted feature order.")
    t<-obj$transform
    pred<-switch(fam,
      MEAN=rep(obj$model,nrow(X)),
      PLSR={loadNamespace("pls");as.numeric(stats::predict(obj$model,newdata=list(x=X),ncomp=obj$params$ncomp))},
      SVR={loadNamespace("e1071");stats::predict(obj$model,sweep(X,2L,t$x_center,"-"))},
      ENET={x<-u3_std(X,t$x_center,t$x_scale);(as.numeric(x %*% obj$model$beta)+obj$model$intercept)*t$y_scale+t$y_center},
      RF={loadNamespace("randomForest");stats::predict(obj$model,X)},
      XGB=stats::predict(obj$model,xgboost::xgb.DMatrix(X,nthread=1L)),
      ANN={loadNamespace("nnet");sx<-u3_ann_scores(t,X)
           vals<-lapply(obj$model,function(nn) as.numeric(stats::predict(nn,sx,type="raw"))*t$y_scale+t$y_center)
           if(length(vals)!=3L || any(vapply(vals,length,integer(1))!=nrow(X)) || any(!is.finite(unlist(vals)))) stop("Invalid ANN member output.")
           Reduce("+",vals)/3})
    if(length(pred)!=nrow(X) || any(!is.finite(pred))) stop("Unexpected or nonfinite prediction.")
    as.numeric(pred)
  }, "u3_predict_error",list(family_id=fam,config_id=obj$config_id))
}

