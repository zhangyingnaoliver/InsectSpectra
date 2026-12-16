args <- commandArgs(trailingOnly=TRUE)
if (length(args) != 1L) stop("expected output JSON")
pkgs <- c("pls","e1071","glmnet","randomForest","xgboost","nnet","signal","jsonlite","digest")
present <- pkgs[vapply(pkgs,requireNamespace,logical(1),quietly=TRUE)]
todo <- present
details <- list()
while (length(todo)) {
  name <- todo[1L]
  todo <- todo[-1L]
  if (!is.null(details[[name]])) next
  desc <- utils::packageDescription(name)
  if (!is.list(desc)) stop("Missing DESCRIPTION for ",name)
  details[[name]] <- list(version=unname(desc$Version),license=unname(desc$License),build_linking_to=desc$LinkingTo)
  needs <- unlist(desc[c("Depends","Imports")],use.names=FALSE)
  if (length(needs)) {
    v <- trimws(sub("\\s*\\(.*\\)","",unlist(strsplit(needs,","))))
    todo <- unique(c(todo,setdiff(v,c("", "R", names(details)))))
  }
}
jsonlite::write_json(list(R=R.version.string,platform=R.version$platform,
  libraries=.libPaths(), missing=as.list(setdiff(pkgs,present)),packages=details[sort(names(details))],
  session=utils::capture.output(utils::sessionInfo())),args[1],pretty=TRUE,auto_unbox=TRUE)

