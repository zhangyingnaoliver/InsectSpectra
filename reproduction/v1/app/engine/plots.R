args <- commandArgs(trailingOnly=TRUE)
out <- args[[1]]; unit <- args[[2]]
x <- read.csv(file.path(out,"predictions.csv"),check.names=FALSE,colClasses=c(observation_id="character"))
m <- read.csv(file.path(out,"metrics_stability.csv"))
mt <- read.csv(file.path(out,"metrics_by_time.csv"))
png(file.path(out,"evaluation.png"),width=1800,height=1280,res=140)
op <- par(mfrow=c(2,2),mar=c(4.1,4.7,2.2,1.1),mgp=c(2.65,.75,0),las=1,cex.axis=.84)
teal <- "#106F73"; gray <- "#535E65"; pale <- grDevices::adjustcolor(teal,alpha.f=.35)
unavailable <- function(title) {plot.new();title(main=title);text(.5,.5,"No complete evaluation",col=gray)}
sel <- x[x$object=="SELECTOR" & is.finite(x$predicted) & is.finite(x$observed),,drop=FALSE]
if(nrow(sel)) {
  lim <- range(c(sel$observed,sel$predicted))
  plot(sel$observed,sel$predicted,xlim=lim,ylim=lim,pch=16,col=pale,
       xlab=paste0("Observed (",unit,")"),ylab=paste0("Predicted (",unit,")"),main="A   Selected workflow")
  abline(0,1,lty=2,col=gray)
  err <- sel$predicted-sel$observed
  plot(sel$observed,err,pch=16,col=pale,xlab=paste0("Observed (",unit,")"),
       ylab=paste0("Predicted minus observed (",unit,")"),main="B   Error by observation")
  abline(h=0,lty=2,col=gray)
} else {unavailable("A   Selected workflow");unavailable("B   Error by observation")}
valid <- m[is.finite(m$mean_rmse),]
if(nrow(valid)) {
  par(mar=c(4.1,5.6,2.2,1.1))
  barplot(valid$mean_rmse,names.arg=valid$object,horiz=TRUE,las=1,cex.names=.8,border=NA,
          col=ifelse(valid$object=="SELECTOR",teal,"#9CAAB1"),xlab=paste0("RMSE (",unit,")"),main="C   Same assessment groups")
} else unavailable("C   Same assessment groups")
par(mar=c(4.1,4.7,2.2,1.1))
bytime <- mt[mt$object=="SELECTOR" & is.finite(mt$mae),]
if(nrow(bytime)) {
  a <- aggregate(bytime$mae,by=list(time=bytime$time_value),FUN=mean)
  plot(a$time,a$x,type="p",pch=16,col=teal,ylim=c(0,max(1e-12,a$x)*1.07),xlab=paste0("Observed (",unit,")"),
       ylab=paste0("Mean absolute error (",unit,")"),main="D   Error at sampled times")
} else unavailable("D   Error at sampled times")
par(op);dev.off()

