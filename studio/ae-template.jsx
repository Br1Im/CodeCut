#target aftereffects
// MIDAS Cut 0.8 / After Effects. Runs in an EMPTY project only.
// All footage references are relative to this script. No expression evaluation.
(function () {
    var data = /*__MIDAS_DATA__*/;
    var here = File($.fileName).parent;
    var grouped = false, i, v, s, part, layer, prop, item, tr, rect, value;
    function local(name) {
        if (!/^[a-zA-Z0-9._-]+$/.test(name) || name.indexOf('..') >= 0) throw Error('Invalid local name.');
        return new File(here.fsName + '/' + name);
    }
    function colour(s) {
        return [parseInt(s.substr(0,2),16)/255, parseInt(s.substr(2,2),16)/255, parseInt(s.substr(4,2),16)/255];
    }
    function t(frame) { return frame / data.fps; }
    function at(l,f,n) { l.startTime=t(f); l.inPoint=t(f); l.outPoint=t(f+n); }
    function tx(l,name) { return l.property('ADBE Transform Group').property(name); }
    function alpha(l,a,b,fade,exit,level) {
        var p=tx(l,'ADBE Opacity');
        if(!fade&&!exit){p.setValue(level);return;}
        if(fade)p.setValueAtTime(t(a),0);
        p.setValueAtTime(t(a+fade),level);
        if(exit){p.setValueAtTime(t(b-exit),level);p.setValueAtTime(t(b),0);}
    }
    function addMedia(comp,folder,d) {
        var f=local(d.file);
        if(!f.exists)throw Error('Missing media: '+d.file);
        var options=new ImportOptions(f);options.sequence=false;
        var footage=app.project.importFile(options);
        footage.parentFolder=folder;
        var l=comp.layers.add(footage);l.name=d.name;at(l,d.start,d.frames);
        return l;
    }
    try {
        var out=local('MIDAS.aep');
        if(out.exists)throw Error('MIDAS.aep already exists. Prepare a fresh package.');
        var p=app.project;
        if(p&&(p.file||p.numItems!==0||p.dirty===true||p.renderQueue.rendering||p.renderQueue.numItems>0))
            throw Error('Keep your current project safe. Save and close it yourself, then open a blank project.');
        if(!p)p=app.newProject();
        if(!p)throw Error('After Effects did not create an empty project.');
        app.beginUndoGroup('MIDAS · editable assembly');grouped=true;
        var plates=p.items.addFolder('01 / Plates');
        var audio=p.items.addFolder('02 / Stems');
        var master=p.items.addComp('MIDAS_Master',data.width,data.height,1,t(data.frames),data.fps);
        master.bgColor=colour(data.palette.ink);
        master.motionBlur=true;
        for(i=0;i<data.visuals.length;i++){
            v=data.visuals[i];layer=addMedia(master,plates,v);
            if(v.still&&data.motion!=='locked'){
                var a=data.motion==='push'?100:107.5,b=data.motion==='push'?107.5:100;
                prop=tx(layer,'ADBE Scale');
                for(var k=0;k<=8;k++){
                    var fraction=k/8,q=a+(b-a)*(.5-.5*Math.cos(Math.PI*fraction));
                    prop.setValueAtTime(t((v.frames-1)*fraction),[q,q]);
                }
            }
        }
        for(i=0;i<data.audio.length;i++)addMedia(master,audio,data.audio[i]);
        for(i=0;i<data.layers.length;i++){
            s=data.layers[i];
            if(s.kind==='solid'){
                layer=master.layers.addSolid(colour(s.colour),s.name,Math.max(4,s.w),Math.max(4,s.h),1,t(s.end-s.start));
                at(layer,s.start,s.end-s.start);
                if(s.extend){
                    prop=tx(layer,'ADBE Scale');
                    prop.setValueAtTime(t(s.start),[1,100]);prop.setValueAtTime(t(s.start+s.fade),[100,100]);
                }
            }else{
                layer=master.layers.addText(s.text);layer.name=s.name;
                prop=layer.property('ADBE Text Properties').property('ADBE Text Document');
                value=prop.value;
                value.resetCharStyle();
                try {value.font=s.serif?'TimesNewRomanPS-BoldMT':(s.weight?'Arial-BoldMT':'ArialMT');} catch(fontError) {}
                value.fontSize=s.size;value.justification=ParagraphJustification.CENTER_JUSTIFY;
                value.applyFill=true;value.fillColor=colour(s.colour);
                value.applyStroke=!!s.outline;
                if(s.outline){value.strokeWidth=Math.max(2,data.width/480);value.strokeColor=[.04,.05,.07];value.strokeOverFill=false;}
                prop.setValue(value);
                rect=layer.sourceRectAtTime(0,false);
                if(rect.width>s.maxWidth){
                    value=prop.value;value.fontSize=Math.max(4,s.size*s.maxWidth/rect.width);
                    prop.setValue(value);rect=layer.sourceRectAtTime(0,false);
                }
                tx(layer,'ADBE Anchor Point').setValue([rect.left+rect.width/2,rect.top+rect.height/2]);
            }
            if(s.kind!=='solid')at(layer,s.start,s.end-s.start);
            prop=tx(layer,'ADBE Position');
            if(s.move>0){
                layer.motionBlur=true;
                prop.setValueAtTime(t(s.start),[s.x,s.y+s.move]);
                prop.setValueAtTime(t(s.start+s.fade*.55),[s.x,s.y+s.move*.13]);
                prop.setValueAtTime(t(s.start+s.fade),[s.x,s.y]);
            }else prop.setValue([s.x,s.y]);
            alpha(layer,s.start,s.end,s.fade,s.exit,s.opacity);
        }
        app.endUndoGroup();grouped=false;
        master.openInViewer();
        master.time=Math.min(t(data.frames-1),t(Math.floor(data.frames*.36)));
        if(out.exists)throw Error('Output already exists. No file was replaced.');
        p.save(out);
    } catch(e) {
        if(grouped)try{app.endUndoGroup();}catch(ignore){}
        var reported=false;
        try {
            var report=local('MIDAS-error.txt');
            if(!report.exists&&report.open('w')){
                report.write(String(e).substr(0,600));report.close();reported=true;
            }
        } catch(ignore2) {}
        if(!reported)alert('MIDAS / '+String(e));
    }
}());

